"""All a place frame needs on a diagram's sheets: its columns, room, title width, lanes and hull (R7419).

A frame owns a run of columns, so frames nest or stand apart and never hold a box of another place.
"""

from dataclasses import dataclass
from functools import reduce
from itertools import takewhile
lazy from collections.abc import Iterable, Iterator, Mapping, Sequence

from fransys_layout.core import grid_up
from fransys_layout.core.geometry import union
from fransys_layout.core.outline import margined, titled_hull
from fransys_layout.core.values import Box, OutlineRoom, Size
from fransys_layout.engines.overview.columns import assign_columns, column_columns
from fransys_layout.engines.overview.order import sorted_by
from fransys_layout.engines.overview.sheet_values import PlacedFrame
from fransys_layout.engines.overview.sizes import tab_rect
from fransys_layout.geometry import WIRING_GRID
lazy from fransys_layout.engines.overview.sheet_values import DiagramBox, DiagramFacts, DiagramLine, Ident

type Chains = Mapping[Ident, tuple[Ident, ...]]


@dataclass(frozen=True, slots=True)
class Sides:
    """Per column, in G: the margins of the frames opening at its left and closing at its right, and of those shared with each neighbour."""

    opens: Sequence[int]
    closes: Sequence[int]
    held_l: Sequence[int]
    held_r: Sequence[int]


def chains(facts: DiagramFacts) -> Chains:
    """The places round each box, outermost first."""
    return {b.box: b.places for b in facts.boxes}


def common(a: tuple[Ident, ...], b: tuple[Ident, ...]) -> int:
    """How many frames hold both chains."""
    return sum(1 for _ in takewhile(lambda p: p[0] == p[1], zip(a, b, strict=False)))


def margin(facts: DiagramFacts) -> int:
    return grid_up(facts.room.margin, WIRING_GRID) if facts.room else 0


def _levels(facts: DiagramFacts) -> int:
    return max((len(b.places) for b in facts.boxes), default=0)


def top_room(facts: DiagramFacts) -> int:
    """The room every frame level takes above its members: title slot and margin."""
    if (room := facts.room) is None:
        return 0
    return _levels(facts) * grid_up(room.title_y + room.title_height + room.margin, WIRING_GRID)


def bottom_room(facts: DiagramFacts) -> int:
    return _levels(facts) * margin(facts)


@dataclass(frozen=True, slots=True)
class _Columns:
    """What the columns of each frame are read from: the lines, the places and each box's stage."""

    joined: Sequence[tuple[Ident, Ident]]
    places: Chains
    stage: Mapping[Ident, int]


def _arrival(found: Iterable[Ident | None]) -> dict[Ident | None, int]:
    """Each thing's arrival place, the tie-break of `sorted_by`."""
    return {thing: n for n, thing in enumerate(found)}


def _inner_first(places: Iterable[tuple[Ident, ...]], depth: int = 0) -> Iterator[tuple[Ident, ...]]:
    """Every frame's chain in `places`, each after the frames inside it."""
    held: dict[Ident, list[tuple[Ident, ...]]] = {}
    for chain in places:
        if len(chain) > depth:
            held.setdefault(chain[depth], []).append(chain)
    for inside in held.values():
        yield from _inner_first(inside, depth + 1)
        yield inside[0][: depth + 1]


def _outer_first(held: Iterable[tuple[Ident, ...]]) -> list[tuple[Ident, ...]]:
    """The chains of `held` level by level, outermost first, a frame's children in their `held` order."""
    found, level = [], [c for c in held if len(c) == 1]
    while level:
        found += level
        level = [c for parent in level for c in held if c[:-1] == parent]
    return found


def _direct(ctx: _Columns, held: tuple[Ident, ...], *, first: bool) -> list[tuple[Ident, ...]]:
    """The columns of the boxes standing directly in one frame."""
    inside = set(held)
    intra = [(a, b) for a, b in ctx.joined if a in inside and b in inside]
    ports = tuple(b for b in held if any((a == b and c not in inside) or (c == b and a not in inside) for a, c in ctx.joined))
    if not ports:
        return list(assign_columns(held, intra))
    left = [b for b in held if b not in ports] if first else []
    return [col for col in column_columns(held, intra, ports, left) if col]


def _runs(ctx: _Columns, members: Sequence[Ident], depth: int, at: tuple[int, int]) -> list[tuple[Ident, ...]]:
    """The columns of `members`, each child frame a run of its own, the runs ordered by their mean stage."""
    groups: dict[Ident | None, list[Ident]] = {}
    for b in members:
        groups.setdefault(ctx.places[b][depth] if len(ctx.places[b]) > depth else None, []).append(b)
    stages = tuple(range(max(ctx.stage.values()) + 1))  # the reference rows: stage n is row n
    by_stage = sorted_by(tuple(groups), stages, {n: [ctx.stage[b] for b in held] for n, held in groups.items()}, _arrival(groups))
    order = [(node, groups[node]) for node in by_stage]
    out: list[tuple[Ident, ...]] = []
    for n, (node, held) in enumerate(order):
        where, total = (n, len(order)) if len(order) > 1 else at
        inner = node is not None
        out += _runs(ctx, held, depth + 1, (n, len(order))) if inner else _direct(ctx, tuple(held), first=where == 0 and total > 1)
    return out


def framed_columns(ids: tuple[Ident, ...], joined: Sequence[tuple[Ident, Ident]], places: Chains) -> tuple[tuple[Ident, ...], ...]:
    """Columns where each frame owns a run; in a frame, the boxes with a line leaving its own boxes share one column (rule B)."""
    stage = {b: c for c, col in enumerate(assign_columns(ids, joined)) for b in col}
    ctx = _Columns(joined, places, stage)
    return tuple(_runs(ctx, ids, 0, (0, 1)))


def sides(facts: DiagramFacts, columns: Sequence[Sequence[Ident]]) -> Sides:
    """The frame margins standing beside each column."""
    if not facts.frames:
        zero = (0,) * len(columns)
        return Sides(zero, zero, zero, zero)
    places, m = chains(facts), margin(facts)
    chain = [places[col[0]] for col in columns]
    left = [common(chain[c - 1], chain[c]) if c else 0 for c in range(len(chain))]
    right = [*left[1:], 0]
    return Sides(
        opens=[(len(x) - shared) * m for x, shared in zip(chain, left, strict=True)],
        closes=[(len(x) - shared) * m for x, shared in zip(chain, right, strict=True)],
        held_l=[shared * m for shared in left],
        held_r=[shared * m for shared in right],
    )


def widened(
    facts: DiagramFacts, columns: Sequence[Sequence[Ident]], split: Sequence[Sequence[tuple[int, int]]], widths: Sequence[int]
) -> tuple[int, ...]:
    """`widths` with each frame's first column on each sheet widened until the frame holds its title."""
    out, places, m = list(widths), chains(facts), margin(facts)
    if (at := facts.room) is None:
        return tuple(out)
    titles = {t.frame: t for t in facts.frames}
    for chain in _inner_first(places.values()):
        title = titles[chain[-1]]
        for sheet in split:
            held = [c for c, _ in sheet if title.frame in places[columns[c][0]]]
            need = at.title_x + title.width - sum(out[c] for c in held) - 2 * m
            if held and need > 0:
                out[held[0]] += grid_up(need, WIRING_GRID)
    return tuple(out)


@dataclass(frozen=True, slots=True)
class _Lanes:
    """What the lanes are stacked from: the skipping lines, the places, each box's bottom."""

    skips: Sequence[tuple[int, Ident, Ident]]
    places: Chains
    bottoms: Mapping[Ident, int]
    pitch: int
    margin: int


def _lowest(ctx: _Lanes, prefix: tuple[Ident, ...]) -> tuple[int, dict[int, int]]:
    """The lowest point of the frame `prefix` (empty: the drawing) and the lane y of each line skipping inside it."""
    depth = len(prefix)
    held = [b for b in ctx.bottoms if ctx.places[b][:depth] == prefix]
    children = dict.fromkeys(ctx.places[b][depth] for b in held if len(ctx.places[b]) > depth)
    inner = [_lowest(ctx, (*prefix, child)) for child in children]
    low = max([ctx.bottoms[b] for b in held if len(ctx.places[b]) == depth] + [one for one, _ in inner], default=0)
    found = {line: y for _, lanes_in in inner for line, y in lanes_in.items()}
    for line, a, b in ctx.skips:
        if ctx.places[a][: common(ctx.places[a], ctx.places[b])] == prefix:
            low += ctx.pitch
            found[line] = low
    return low + (ctx.margin if prefix else 0), found


def lanes(facts: DiagramFacts, skips: Sequence[tuple[int, Ident, Ident]], bottoms: Mapping[Ident, int]) -> tuple[dict[int, int], int]:
    """Each skipping line's lane y, inside the innermost frame holding both its ends, and the lowest point of the drawing.

    `skips` is (line, one end's box, the other's), shortest first; a longer line's lane runs below a shorter one's.
    """
    low, found = _lowest(_Lanes(skips, chains(facts), bottoms, facts.track_pitch, margin(facts)), ())
    return found, low


def _box_rect(box: DiagramBox, text_height: int) -> Box:
    """The box with its tabs."""
    return reduce(union, (tab_rect(box, tab, text_height) for tab in box.tabs), Box(box.x, box.y, box.width, box.height))


def sheet_frames(facts: DiagramFacts, boxes: Sequence[DiagramBox], lines: Sequence[DiagramLine]) -> tuple[PlacedFrame, ...]:
    """The frames of one sheet, outermost first: the hull of each frame's boxes, child frames and the `lines` whose ends it both holds."""
    if (at := facts.room) is None:
        return ()
    places, titles = chains(facts), {t.frame: t for t in facts.frames}
    slot, least = Box(at.title_x, at.title_y, 0, at.title_height), Size(at.least_width, at.least_height)
    room = OutlineRoom(at.margin, slot, least, tuple((str(t.frame), t.width) for t in facts.frames))
    held: dict[tuple[Ident, ...], list[Box]] = {places[b.box][:d]: [] for b in boxes for d in range(1, len(places[b.box]) + 1)}
    for b in boxes:
        if places[b.box]:
            held[places[b.box]].append(_box_rect(b, facts.text_height))
    for line in lines:
        if shared := places[line.a][: common(places[line.a], places[line.b])]:
            held[shared].extend(Box(p.x, p.y, 0, 0) for p in line.points)
    hulls: dict[tuple[Ident, ...], Box] = {}
    for chain in _inner_first(held):
        inner = [hull for other, hull in hulls.items() if other[:-1] == chain]
        drawn = [made for one in (*held[chain], *inner) if (made := margined(one, room))]
        hulls[chain] = titled_hull(drawn, room, str(chain[-1]))
    return tuple(
        PlacedFrame(
            frame=chain[-1],
            title=titles[chain[-1]].text,
            x=box.x,
            y=box.y,
            width=box.w,
            height=box.h,
            title_x=box.x + at.title_x,
            title_y=box.y + at.title_y,
            title_width=titles[chain[-1]].width,
            title_height=at.title_height,
        )
        for chain, box in ((c, hulls[c]) for c in _outer_first(held))
    )
