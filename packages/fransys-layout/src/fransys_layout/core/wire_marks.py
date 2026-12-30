"""Where a text stands on a wire: each pin's own lead, each run between two dots, and a free spot along them.

It reads wire edges, boxes and sizes only: no model, no text and no symbol kind.
"""

from collections import defaultdict
from itertools import pairwise
from typing import TYPE_CHECKING, NamedTuple

from fransys_model.kernel import UnionFind

from .annex import free_spot
from .clearance import Keep, KeepKind, room
from .geometry import around
from .values import Box

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Mapping, Sequence
    from collections.abc import Set as AbstractSet

    from .values import Size

_BEND = 2  # a plain bend has two edges; a dot has more
XY = tuple[int, int]
Edge = frozenset[XY]


class Lead(NamedTuple):
    """A run that may carry a text: its straight segments (low end first), its edges and the pins whose wires it speaks for.

    `side` is empty for a pin's own lead. A run between two dots holds the pins past one of them: its wires join a pin of `side` to one outside.
    """

    segments: tuple[tuple[XY, XY], ...]
    edges: tuple[Edge, ...]
    pins: tuple[XY, ...]
    side: frozenset[XY] = frozenset()


class MarkPage(NamedTuple):
    """What a text on one page keeps clear of: every wire edge, the solid, closed marker and text boxes.

    A text stands inside `area`, `gap` from its own segment and farther from any other wire.
    """

    edges: Sequence[Edge]
    solids: Sequence[Box]
    markers: Sequence[Box]
    area: Size
    gap: int
    texts: Sequence[Box] = ()


def _walk(start: XY, first: XY, near: Mapping[XY, Sequence[XY]], stops: AbstractSet[XY]) -> list[XY]:
    """The points from `start` through `first` up to the first stop or branch."""
    path = [start, first]
    while path[-1] not in stops and len(near[path[-1]]) == _BEND:
        a, b = near[path[-1]]
        path.append(b if a == path[-2] else a)
    return path


def _straight(path: Sequence[XY]) -> tuple[tuple[XY, XY], ...]:
    """The path's straight runs, low end first."""
    turns = [b for a, b, c in zip(path, path[1:], path[2:], strict=False) if (a[0] == b[0]) != (b[0] == c[0])]
    return tuple((min(a, b), max(a, b)) for a, b in pairwise((path[0], *turns, path[-1])))


def wire_pieces(edges: Iterable[Edge]) -> dict[XY, XY]:
    """Each wire point's drawn piece, named by one of the piece's points."""
    union: UnionFind[XY] = UnionFind()
    joined = tuple(edges)
    for edge in joined:
        union.union(*edge)
    return {point: union.find(point) for edge in joined for point in edge}


def _near(edges: Iterable[Edge]) -> dict[XY, list[XY]]:
    """Each wire point's neighbours."""
    near: dict[XY, list[XY]] = defaultdict(list)
    for a, b in edges:
        near[a].append(b)
        near[b].append(a)
    return near


def _wide(run: Iterable[Edge], edges: Mapping[Edge, frozenset[int]], lanes: Sequence[int]) -> bool:
    """Whether the run holds a wire of more than one lane."""
    return any(lanes[i] > 1 for edge in run for i in edges[edge])


def _beyond(start: XY, near: Mapping[XY, Sequence[XY]], cut: AbstractSet[Edge]) -> set[XY]:
    """The points wired to `start` without an edge of `cut`."""
    seen, todo = {start}, [start]
    while todo:
        at = todo.pop()
        new = [p for p in near[at] if p not in seen and frozenset((at, p)) not in cut]
        seen.update(new)
        todo += new
    return seen


def dot_runs(edges: Mapping[Edge, frozenset[int]], lanes: Sequence[int], stops: AbstractSet[XY]) -> list[Lead]:
    """Each run from a branch to a branch: its pins are every stop of its drawn piece.

    A run of more than one lane, or one a loop goes round, is none.
    """
    near, piece = _near(edges), wire_pieces(edges)
    found: dict[frozenset[Edge], Lead] = {}
    for fork in [at for at, to in near.items() if len(to) > _BEND]:
        for first in near[fork]:
            path = _walk(fork, first, near, stops)
            run = tuple(frozenset(step) for step in pairwise(path))
            cut = frozenset(run)
            if cut in found or len(near[path[-1]]) <= _BEND or _wide(run, edges, lanes):
                continue
            side = frozenset(_beyond(fork, near, cut))
            if path[-1] not in side:
                found[cut] = Lead(_straight(path), run, tuple(at for at in stops if piece.get(at) == piece[fork]), side)
    return list(found.values())


def pin_leads(edges: Mapping[Edge, frozenset[int]], lanes: Sequence[int], stops: AbstractSet[XY]) -> dict[XY, Lead]:
    """Each stop with one drawn direction and its lead: the run up to the next stop or branch.

    `edges` are a page graph's, `lanes` each wire's lane count, `stops` every pin, marker and dot point.
    A run that holds a wire of more than one lane is no pin's lead.
    """
    near = _near(edges)
    found = {}
    for pin in stops:
        if len(near[pin]) != 1:
            continue
        path = _walk(pin, near[pin][0], near, stops)
        run = tuple(frozenset(step) for step in pairwise(path))
        if _wide(run, edges, lanes):
            continue
        both = path[-1] in stops and len(near[path[-1]]) == 1
        found[pin] = Lead(_straight(path), run, (pin, path[-1]) if both else (pin,))
    return found


def _span(edge: Edge) -> Box:
    """The box of one wire edge: zero wide or zero high."""
    (x0, y0), (x1, y1) = edge
    return Box(min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0))


def _along(segment: tuple[XY, XY], size: Size, gap: int) -> Iterator[tuple[tuple[int, ...], Box]]:
    """The boxes of a level text along one segment, ranked from the middle outward: above it, or right then left of it."""
    (x0, y0), (x1, y1) = segment
    flat = y0 == y1
    low, high = (x0, x1) if flat else (y0, y1)
    length, along = high - low, size.w if flat else size.h
    middle = low + (length - along) // 2
    for k in range(length + 1):
        for turn, at in enumerate((middle - k, middle + k) if k else (middle,)):
            if not low <= at <= high - along:
                continue
            rank = (-length, y0, x0, int(not flat), k, turn)
            if flat:
                yield (*rank, 0), Box(at, y0 - gap - size.h, size.w, size.h)
            else:
                yield (*rank, 0), Box(x0 + gap, at, size.w, size.h)
                yield (*rank, 1), Box(x0 - gap - size.w, at, size.w, size.h)


def _nearest_own(box: Box, own: AbstractSet[Box], wires: Sequence[Keep], gap: int) -> bool:
    """Whether every wire within `gap` of `box` is one of `own`, and none is closer than `gap`."""
    hits = room(around(box, gap), wires)
    return all(k.box in own for k in hits) and not room(around(box, gap - 1), hits)


def _spots(
    size: Size, leads: Sequence[Lead], page: MarkPage, held: tuple[Sequence[Keep], Sequence[Keep]]
) -> Iterator[tuple[tuple[int, ...], int, Box]]:
    """Each segment's free spots up to its first one `gap` clear of every solid, as `(rank, lead index, box)`."""
    solids, wires = held
    for index, lead in enumerate(leads):
        own = {_span(edge) for edge in lead.edges}
        for segment in lead.segments:
            (x0, y0), (x1, y1) = segment
            window = around(Box(x0, y0, x1 - x0, y1 - y0), max(size.w, size.h) + 2 * page.gap)  # no spot, grown by the gap, reaches past this
            near, lines = room(window, solids), room(window, wires)
            for rank, box in _along(segment, size, page.gap):
                if free_spot(box, (near, ()), page.area) and _nearest_own(box, own, lines, page.gap):
                    crowded = bool(room(around(box, page.gap - 1), near))
                    yield (bool(lead.side), crowded, *rank), index, box
                    if not crowded:
                        break


def _keeps(page: MarkPage) -> tuple[list[Keep], list[Keep]]:
    """The page's solid, marker and text boxes, and its wires, as keeps."""
    kinds = (page.solids, KeepKind.BODY), (page.markers, KeepKind.MARKER), (page.texts, KeepKind.TEXT)
    solids = [Keep("", box, kind, "") for boxes, kind in kinds for box in boxes]
    return solids, [Keep("", _span(edge), KeepKind.WIRE, "") for edge in page.edges]


def place_marks[K](requests: Sequence[tuple[K, Size, Sequence[Lead]]], page: MarkPage) -> tuple[dict[K, Box], tuple[K, ...]]:
    """Each request's box on one of its leads, and the keys that got none; requests stand in the order given.

    A request is a key, the text's size and the leads that may carry it. A pin's lead goes before a run
    between dots; then a spot `gap` clear of every solid before one that only touches; then the longest
    segment, from its middle outward. A lead already marked needs no second text: its request gets
    neither a box nor a place among the unplaced.
    """
    solids, wires = _keeps(page)
    marked: set[Edge] = set()
    placed: dict[K, Box] = {}
    unplaced: list[K] = []
    for key, size, leads in requests:
        if any(marked.intersection(lead.edges) for lead in leads):
            continue
        best = min(_spots(size, leads, page, (solids, wires)), default=None)
        if best is None:
            unplaced.append(key)
        else:
            _, index, box = best
            placed[key] = box
            marked.update(leads[index].edges)
            solids.append(Keep("", box, KeepKind.TEXT, ""))
    return placed, tuple(unplaced)
