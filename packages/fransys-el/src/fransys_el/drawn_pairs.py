"""CONNECTION_DRAWN_TWICE and DANGLING_WIRE_END over the drawn netlist (DRAWN-NETLIST, el-0052).

A page whose wires close a loop through two ports or more draws a connection twice. A wire end meets a
symbol port, a dot, a marker, another wire or a lane end the netlist joins (el-0086).
"""

from collections import defaultdict
from typing import TYPE_CHECKING

from fransys_model.kernel import UnionFind

from .drawn_finding import drawn_finding
from .drawn_netlist import is_marker
from .drawn_places import Spot, finding_at

if TYPE_CHECKING:
    from fransys_model.kernel import Finding, Id
    from fransys_model.layout import Page

    from .drawn_netlist import Netlist, PagePart
    from .drawn_places import Places

__all__ = ["dangling_findings", "loop_findings"]

_MIN_PORTS = 2
XY = tuple[int, int]


def _loops(part: PagePart) -> tuple[UnionFind[XY], set[XY]]:
    """The page's pieces, and those whose edges close a loop."""
    union: UnionFind[XY] = UnionFind()
    closing: list[XY] = []
    for edge in part.graph.edges:
        a, b = tuple(edge)
        if union.find(a) == union.find(b):
            closing.append(a)
        else:
            union.union(a, b)
    return union, {union.find(a) for a in closing}


def loop_findings(net: Netlist) -> tuple[Finding, ...]:
    """CONNECTION_DRAWN_TWICE per page piece that closes a loop and holds two ports or more."""
    found = []
    for page, part in net.pages.items():
        union, loops = _loops(part)
        for root in loops:
            held = [p for p, at in part.ports.items() if union.find(at) == root]
            if len(held) >= _MIN_PORTS:
                ids = [net.ids[p] for p in held[:_MIN_PORTS]]
                found.append(drawn_finding("CONNECTION_DRAWN_TWICE", (page, *ids), "a loop of wires"))
    return tuple(found)


def _pinned(net: Netlist, page: Id[Page]) -> set[XY]:
    """The nodes of one page whose piece holds a port: ink that joins no pin meets nothing (R4326.2)."""
    pins = {net.union.find(place) for places in net.placed.values() for place in places}
    return {at for at in net.pages[page].nodes if net.union.find((page, at)) in pins}


def _met(part: PagePart, pinned: set[XY]) -> set[XY]:
    """The points of one page a wire end may stand on: a symbol point, a dotless T on a piece with a pin."""
    found = set(part.anchors)
    found.update(at for at, _, _ in part.graph.tees if at in pinned)
    return found


def _leaving(part: PagePart) -> dict[XY, dict[int, set[tuple[int, int]]]]:
    """Per node, per wire, the ways (the sign of each axis towards the edge's other node) its edges leave the node in the page graph."""
    found: dict[XY, dict[int, set[tuple[int, int]]]] = defaultdict(lambda: defaultdict(set))
    for edge, ids in part.graph.edges.items():
        for at in edge:
            (x, y), *_ = edge - {at}
            found[at].update({i: found[at][i] | {_sign(at, (x, y))} for i in ids})
    return found


def _sign(a: XY, b: XY) -> tuple[int, int]:
    dx, dy = b[0] - a[0], b[1] - a[1]
    return ((dx > 0) - (dx < 0), (dy > 0) - (dy < 0))


def _stands(part: PagePart, pinned: set[XY]) -> dict[XY, set[str]]:
    """The nets of the reference markers standing at each point of one page, on a piece with a pin."""
    found: dict[XY, set[str]] = defaultdict(set)
    for s in part.drawing.symbols:
        if is_marker(s) and (s.x, s.y) in pinned:
            found[(s.x, s.y)].add(s.net)
    return found


def dangling_findings(net: Netlist, places: Places) -> tuple[Finding, ...]:
    """DANGLING_WIRE_END per wire end that meets no port, dot, wire or marker of its own net, and per lane foot whose piece holds no port."""
    found = []
    for page, part in net.pages.items():
        pinned = _pinned(net, page)
        met, leaving, stands = _met(part, pinned) | {at for there, at in net.lanes.joined if there == page}, _leaving(part), _stands(part, pinned)
        for i, wire in enumerate(part.drawing.wires):
            found.extend(
                finding_at(places, "DANGLING_WIRE_END", page, f"wire end at {at[0]}, {at[1]}", Spot(wire.net, at))
                for at in {wire.points[0], wire.points[-1]}
                if (page, at) in net.lanes.bare
                or (
                    at not in met
                    and wire.net not in stands.get(at, ())
                    and not any(j != i and not ways & leaving.get(at, {}).get(i, set()) for j, ways in leaving.get(at, {}).items())
                )
            )
    return tuple(found)
