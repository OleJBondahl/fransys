"""The lanes of a bundle across a cut, joined by their order (READ-LANES, S2b, R1957).

One arrow stands for a bundle; its other lanes run on to the same cut end (RAIL-LANES). A reader pairs the k-th lane
below one read marker with the k-th lane below the next. A foot's net is the model's net of a port its own ink reaches
(`Netlist.net`), never a wire's label. The feet pair only where both sides read the same nets in the same order.
"""

from collections import defaultdict
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from electrical_symbols import MARKER_SLOT

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping

    from fransys_layout.core import Box
    from fransys_model.kernel import Id, UnionFind
    from fransys_model.layout import Page

    from .drawn_netlist import PagePart
    from .drawn_references import References

__all__ = ["Lanes", "join_lanes", "on_flag_edge", "sole"]

XY = tuple[int, int]
type _Node = tuple[Id[Page], XY]


@dataclass(frozen=True)
class Lanes:
    """The feet the order check joined, and the feet whose piece holds no port of the page."""

    joined: set[_Node] = field(default_factory=set)
    bare: set[_Node] = field(default_factory=set)
    pairs: list[tuple[_Node, _Node]] = field(default_factory=list)  # the joins made


def on_flag_edge(box: Box, at: XY, point: XY, piece: Callable[[XY], object]) -> bool:
    """True when `point` lies on the flat edge of the marker at `at` (its port), `piece` giving a point's piece of ink (R3568, R4057, R4066).

    The edge is the vertical side the port stands on. A turned arrow's port is mid top or bottom: an end inside the body on
    its column counts only when joined to the port's own drawn wire, never a foreign lane's.
    """
    return point == at or (point[0] == at[0] and box.y < point[1] < box.y + box.h and (at[0] in (box.x, box.x + box.w) or piece(point) == piece(at)))


def _feet(part: PagePart, at: XY, piece: Callable[[XY], object]) -> list[XY]:
    """The wire ends on the flat edge of the marker at `at`, top to bottom: the lanes one arrow stands for (R903, R1664, R3372, R4057).

    The marker's outline bounds them: a lane another bundle runs elsewhere, or that stops short of this x, is not on it.
    """
    boxes = [s.outline for s in part.drawing.symbols if MARKER_SLOT in dict(s.slots) and s.outline is not None and (s.x, s.y) == at]
    ends = {end for w in part.drawing.wires for end in (w.points[0], w.points[-1]) if any(on_flag_edge(b, at, end, piece) for b in boxes)}
    return sorted(ends, key=lambda e: (e[1], e[0]))


def _held(page: Id[Page], part: PagePart, union: UnionFind[_Node]) -> dict[object, set[str]]:
    """The ports of `page`, by the piece that holds them."""
    held: dict[object, set[str]] = defaultdict(set)
    for port, at in part.ports.items():
        held[union.find((page, at))].add(port)
    return held


def _read(held: Mapping[object, set[str]], union: UnionFind[_Node], page: Id[Page], feet: Iterable[XY]) -> list[tuple[XY, set[str]]]:
    """Each foot with the ports its piece holds on the page."""
    return [(end, held.get(union.find((page, end)), set())) for end in feet]


def sole[T](values: Iterable[T]) -> T | None:
    """The one value `values` all agree on; None for none or several."""
    found = set(values)
    return next(iter(found)) if len(found) == 1 else None


def _net(ports: set[str], nets: Mapping[str, str]) -> str | None:
    """The one net of `ports`: None for none (a bare foot) or two (a short, already found)."""
    return sole(nets[p] for p in ports)


def _order(page: Id[Page], feet: list[tuple[XY, set[str]]], nets: Mapping[str, str], through: Mapping[_Node, str]) -> dict[str, XY]:
    """The first foot of each net, top to bottom; a passing lane's foot has the net of its arrows."""
    found: dict[str, XY] = {}
    for end, ports in feet:
        if (net := through.get((page, end)) or _net(ports, nets)) is not None:
            found.setdefault(net, end)
    return found


def _pairs(
    sides: list[tuple[Id[Page], list[tuple[XY, set[str]]]]],
    nets: Mapping[str, str],
    through: Mapping[_Node, str],
    on_ink: Callable[[_Node], bool],
) -> list[tuple[_Node, _Node]]:
    """The feet of the first side paired with those of each later side that read the same nets in the same order, both on the arrow's ink."""
    (page, feet), *rest = sides
    pairs: list[tuple[_Node, _Node]] = []
    for there, others in rest:
        ours, theirs = _order(page, feet, nets, through), _order(there, others, nets, through)
        common = [net for net in ours if net in theirs]
        if common == [net for net in theirs if net in ours]:
            pairs.extend(((page, ours[net]), (there, theirs[net])) for net in common if on_ink((page, ours[net])) and on_ink((there, theirs[net])))
    return pairs


type _Kth = tuple[_Node, set[str]] | None


def _kth(others: list[tuple[Id[Page], list[tuple[XY, set[str]]]]], k: int) -> list[_Kth]:
    """The k-th lane under each other end of a reference, with the ports of its piece; None where an end has no k-th lane."""
    return [((page, feet[k][0]), feet[k][1]) if k < len(feet) else None for page, feet in others]


def _chains(links: Mapping[object, set[object]]) -> dict[object, object]:
    """Each piece with the first piece of its chain: portless lanes linked across arrows, k-th lane to k-th lane, are one chain."""
    out: dict[object, object] = {}
    for start in links:
        todo = [start]
        while todo:
            if (piece := todo.pop()) not in out:
                out[piece] = start
                todo.extend(links[piece])
    return out


@dataclass(frozen=True)
class _Reader:
    """What reads a foot: the pages, the piece each page's ports are in, and the union."""

    pages: Mapping[Id[Page], PagePart]
    held: Mapping[Id[Page], Mapping[object, set[str]]]
    union: UnionFind[_Node]

    def piece(self, page: Id[Page]) -> Callable[[XY], object]:
        """A point of `page` to its piece of drawn ink in the union."""
        return lambda point: self.union.find((page, point))

    def on_ink(self, node: _Node) -> bool:
        """True when the foot lies on the ink of a reference marker's flat edge (R3541, R3568)."""
        return any(
            MARKER_SLOT in dict(s.slots) and s.outline is not None and on_flag_edge(s.outline, (s.x, s.y), node[1], self.piece(node[0]))
            for s in self.pages[node[0]].drawing.symbols
        )

    def feet(self, page: Id[Page], at: XY) -> list[tuple[XY, set[str]]]:
        """The feet of the arrow at `at` with the ports of their pieces."""
        return _read(self.held[page], self.union, page, _feet(self.pages[page], at, self.piece(page)))

    def targets(self, refs: References) -> dict[_Node, tuple[_Node, list[_Kth]]]:
        """Each portless foot under an arrow whose reference is read at both ends: the arrow, and the k-th lane at its other ends."""
        found: dict[_Node, tuple[_Node, list[_Kth]]] = {}
        for arrows in (a for a in refs.groups.values() if len(a) > 1):
            feet = {arrow: self.feet(*arrow) for arrow in arrows}
            for arrow, mine in feet.items():
                others = [(other[0], f) for other, f in feet.items() if other != arrow]
                found.update({(arrow[0], end): (arrow, _kth(others, k)) for k, (end, ports) in enumerate(mine) if not ports})
        return found

    def passing(self, refs: References, nets: Mapping[str, str]) -> dict[_Node, str]:
        """The feet of a chain of lanes with no port on the page, arrow to arrow, whose drawn lanes at the chain's ends read one net (R2065).

        A chain meets two arrows or more, and each foot has a k-th lane at every other end of its arrow.
        """
        found = self.targets(refs)
        piece = {foot: self.union.find(foot) for foot in found}
        links: dict[object, set[object]] = {p: set() for p in piece.values()}
        for foot, (_, lanes) in found.items():
            for node, _ports in (k for k in lanes if k is not None and k[0] in piece):
                links[piece[foot]].add(piece[node])
                links[piece[node]].add(piece[foot])
        chain = _chains(links)
        arrows: dict[object, set[_Node]] = defaultdict(set)
        read: dict[object, list[str | None]] = defaultdict(list)
        for foot, (arrow, lanes) in found.items():
            arrows[chain[piece[foot]]].add(arrow)
            read[chain[piece[foot]]] += [None if k is None else _net(k[1], nets) for k in lanes if k is None or k[0] not in piece]
        return {foot: net for foot in found if len(arrows[c := chain[piece[foot]]]) > 1 and (net := sole(read[c])) is not None}


def join_lanes(union: UnionFind[_Node], pages: Mapping[Id[Page], PagePart], refs: References, nets: Mapping[str, str]) -> Lanes:
    """Join, across each read reference, the lane feet whose nets stand in one order on both sides; meet the feet a read stub lists (R1957).

    A pair or star side that reads other nets in the other order joins nothing: its feet stay unmet. A stub meets the feet whose
    piece holds a port its text lists. A foot with no port is a fault.
    """
    reader = _Reader(pages, {page: _held(page, part, union) for page, part in pages.items()}, union)
    read = [[(page, reader.feet(page, at)) for page, at in nodes] for nodes in refs.groups.values()]
    passing = reader.passing(refs, nets)
    pairs = [pair for sides in read if len(sides) > 1 for pair in _pairs(sides, nets, passing, reader.on_ink)]
    listed = {(page, end) for (page, at), ports in refs.stubs.items() for end, held in reader.feet(page, at) if held & ports}
    alone = [[(page, reader.feet(page, at))] for page, at in refs.stubs]
    bare = {(page, end) for side in (*read, *alone) for page, found in side for end, ports in found if not ports} - passing.keys()
    for a, b in pairs:  # after every read: a join moves the roots the readings are keyed by
        union.union(a, b)
    return Lanes({node for pair in pairs for node in pair} | listed | passing.keys(), bare, pairs)
