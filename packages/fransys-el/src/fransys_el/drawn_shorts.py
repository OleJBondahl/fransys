"""DRAWING_SHORTS_NODES, MISSING_JUNCTION_DOT, DOT_ON_CROSSING and WIRE_OVER_TERMINAL_TIP over the drawn netlist.

A piece of the drawings that holds ports of two physical nets is a short, unless a bundle trunk
carries it. A wire that ends on another wire with no dot is a short when the two hold different
nets, else a missing dot; so is any end or vertex of three or more ink directions with no dot and no pin.
A dot on a crossing and a wire over a pin tip are wrong. A one-lane wire ends on ports of two nets: a wrong port.
"""

from collections import defaultdict
from typing import TYPE_CHECKING

from .drawn_finding import drawn_finding
from .drawn_places import Spot, finding_at, finding_named
from .drawn_rails import rail_groups

if TYPE_CHECKING:
    from fransys_model.kernel import Finding, Id, Model
    from fransys_model.layout import Page
    from fransys_model.vocab import Terminal

    from .drawn_netlist import Netlist, PagePart
    from .drawn_places import Places

__all__ = ["ink_findings", "short_findings"]

XY = tuple[int, int]
_BARE = "three or more ink directions meet with no junction dot and no pin"


def _piece_nets(net: Netlist) -> dict[object, dict[str, Id[Terminal]]]:
    """For each piece, its reached ports' nets, each with one port of it."""
    found: dict[object, dict[str, Id[Terminal]]] = defaultdict(dict)
    for port in net.placed:
        if net.reached(port):
            for root in net.roots(port):
                found[root].setdefault(net.net(port), net.ids[port])
    return found


def _wire_roots(net: Netlist) -> dict[tuple[Id[Page], int], object]:
    """The piece of each (page, wire index)."""
    roots: dict[tuple[Id[Page], int], object] = {}
    for page, part in net.pages.items():
        for edge, wires in part.graph.edges.items():
            root = net.union.find((page, next(iter(edge))))
            for i in wires:
                roots.setdefault((page, i), root)
    return roots


def _tee_finding(places: Places, page: Id[Page], at: XY, nets: dict[str, Id[Terminal]], printed: list[set[str]]) -> Finding:
    where = f"a wire ends on another at {at} with no junction dot"
    if len(nets) > 1 and not _one_text(nets, printed):
        return finding_named(places, "DRAWING_SHORTS_NODES", page, where, tuple(nets.values()))
    return finding_named(places, "MISSING_JUNCTION_DOT", page, where, tuple(nets.values()))


def _one_text(held: dict[str, Id[Terminal]], printed: list[set[str]]) -> bool:
    """True when every net of `held` prints one rail text: RAIL_IDENTITY_SHARED names that fault and its fix."""
    return any(held.keys() <= one for one in printed)


def short_findings(net: Netlist, model: Model, places: Places) -> tuple[Finding, ...]:
    """DRAWING_SHORTS_NODES per piece with two nets, unless they print one rail text; each dotless T is a short or a missing dot."""
    printed = [set(held) for held in rail_groups(net, model).values()]
    nets = _piece_nets(net)
    roots = _wire_roots(net)
    found = [
        drawn_finding("DRAWING_SHORTS_NODES", tuple(held.values()), f"{len(held)} nets in one piece")
        for held in nets.values()
        if len(held) > 1 and not _one_text(held, printed)
    ]
    for page, part in net.pages.items():
        for at, ending, through in part.graph.tees:
            here = nets.get(roots.get((page, ending)), {})
            there = nets.get(roots.get((page, through)), {})
            found.append(_tee_finding(places, page, at, {**here, **there}, printed))
    return tuple(found)


def _spot(part: PagePart, at: XY, wire: int | None = None) -> Spot | None:
    """The point `at` on `wire`, else on the first wire that touches it; None when no wire does."""
    i = wire if wire is not None else next((i for edge, ids in part.graph.edges.items() if at in edge for i in ids), None)
    return None if i is None else Spot(part.drawing.wires[i].net, at)


def ink_findings(net: Netlist, places: Places) -> tuple[Finding, ...]:
    """MISSING_JUNCTION_DOT per bare joint a dotless T does not name, DOT_ON_CROSSING and WIRE_OVER_TERMINAL_TIP."""
    found: list[Finding] = []
    for page, part in net.pages.items():
        graph = part.graph
        tees = {at for at, _, _ in graph.tees}
        found += [finding_at(places, "MISSING_JUNCTION_DOT", page, f"{_BARE} at {at}", _spot(part, at)) for at in graph.bare_joints if at not in tees]
        found += [
            finding_at(places, "DOT_ON_CROSSING", page, f"a junction dot at {at} stands where two wires cross", _spot(part, at))
            for at in graph.dot_crossings
        ]
        found += [
            finding_at(places, "WIRE_OVER_TERMINAL_TIP", page, f"wire {i} passes over the pin tip at {at}", _spot(part, at, i))
            for at, i in graph.over_tips
        ]
    return tuple(found)
