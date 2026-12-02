"""INK_WITHOUT_CONDUCTOR: every wire the drawing joins between ports is a conductor of the model (CONDUCTOR-INK, CP-S2c-2).

Per page, a piece is a run (two port points) or a cluster (three or more joined by dots). A run stands for a conductor between
the classes of its two ends; a cluster, for conductors that join its classes into one set. A class is the ports one symbol node
joins (`Netlist.joins`) or a part's own join (`derive.port_joins`). A piece that holds a bundle lane foot or touches a power
symbol is joined by the arrow or the potential: its ports need only be one net. A marker off a port point joins its piece to
another piece, never the ports of one piece to each other: the conductors among the piece's own classes and those the marker
reaches must join them.
A class merges ports of one net only. A tag, on a port point or off it, joins its piece to the pieces its pair reaches (R4324): the ports
of the piece and of those pieces, a piece with one terminal or none included, are one net (R4326).
The expected pairs are `far_pins`.
"""

from collections import defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING

from fransys_model.derive import far_pins, port_designation, port_joins
from fransys_model.kernel import UnionFind

from .drawn_finding import drawn_finding
from .drawn_netlist import is_marker

if TYPE_CHECKING:
    from fransys_model.kernel import Finding, Id, Model
    from fransys_model.layout import Page

    from .drawn_netlist import Netlist, PagePart

__all__ = ["ink_without_conductor"]

XY = tuple[int, int]
_RUN = 2  # terminals of a run; a cluster holds more
type _Pairs = set[frozenset[str]]


def _pairs(model: Model, net: Netlist, classes: UnionFind[str]) -> _Pairs:
    """The class pair of each conductor of the model: the ink may join these and no other classes."""
    return {frozenset((classes.find(near.value), classes.find(far.value))) for near, far in far_pins(model, net.ids.values())}


def _run_stands(ends: list[set[str]], pairs: _Pairs) -> bool:
    """True when one conductor, or one symbol node, joins a class of the run's first end to a class of its second."""
    first, second = ends
    return any(a == b or frozenset((a, b)) in pairs for a in first for b in second)


def _stands(ends: list[set[str]], pairs: _Pairs, *, read: bool, reach: set[str]) -> bool:
    """A run needs a conductor; a cluster, conductors among its classes and those a marker reaches; a piece another rule reads, one net."""
    if len(ends) == _RUN and not read and not reach:
        return _run_stands(ends, pairs)
    held = set().union(*ends)
    tree = UnionFind()
    for pair in pairs:
        if read or pair <= held | reach:
            tree.union(*pair)
    return len({tree.find(c) for c in held}) == 1


def _pieces(part: PagePart, terminal: set[XY]) -> list[tuple[set[XY], set[XY]]]:
    """Each piece's terminals and nodes: a wire between two terminals, or the points of a cluster joined away from every terminal."""
    edges = [tuple(edge) for edge in part.graph.edges]
    free = UnionFind()
    for a, b in edges:
        if a not in terminal and b not in terminal:
            free.union(a, b)
    ends: dict[object, set[XY]] = defaultdict(set)
    nodes: dict[object, set[XY]] = defaultdict(set)
    for a, b in edges:
        loose = next((p for p in (a, b) if p not in terminal), None)
        key = frozenset((a, b)) if loose is None else free.find(loose)
        ends[key] |= {p for p in (a, b) if p in terminal}
        nodes[key] |= {a, b}
    return [(ends[key], nodes[key]) for key in nodes]


def _tags(net: Netlist, page: Id[Page]) -> set[XY]:
    """The points of the page's reference markers, on a port point or off it."""
    return {(s.x, s.y) for s in net.pages[page].drawing.symbols if is_marker(s)}


def _finding(model: Model, net: Netlist, page: Id[Page], ports: list[str], why: str) -> Finding:
    """The finding for the ports a piece of ink or a tag joins: `why` says what is missing."""
    names = ", ".join(port_designation(model, net.ids[port]) for port in ports)
    return drawn_finding("INK_WITHOUT_CONDUCTOR", (page, *(net.ids[port] for port in ports)), f"the wires join {names} {why}")


@dataclass(frozen=True)
class _PageRead:
    """One page read for INK_WITHOUT_CONDUCTOR: the netlist, the classes, the expected pairs and the ports each piece of the union holds."""

    net: Netlist
    page: Id[Page]
    classes: UnionFind[str]
    pairs: _Pairs
    by_root: dict[object, dict[str, None]]

    @property
    def part(self) -> PagePart:
        return self.net.pages[self.page]

    @property
    def by_point(self) -> dict[XY, list[str]]:
        found: dict[XY, list[str]] = defaultdict(list)
        for port, at in self.part.ports.items():
            found[at].append(port)
        return found

    def reached(self, points: set[XY]) -> dict[str, None]:
        """The ports of the pieces the points stand in, in `net.placed` order."""
        return {port: None for at in points for port in self.by_root[self.net.union.find((self.page, at))]}

    def judge(self, terminals: set[XY], nodes: set[XY], tags: set[XY], read: set[XY]) -> tuple[list[str], str] | None:
        """The ports and the missing thing of a piece whose tags join ports of two nets or whose ink needs a conductor, else none."""
        own = [port for port, at in self.part.ports.items() if at in terminals]
        held = [*own, *(p for p in self.reached(nodes & tags) if p not in own)]
        if len({self.net.nets.get(port) for port in held}) > 1:
            return held, "though they are on two nets"
        by_point = self.by_point
        ends = [{self.classes.find(port) for port in by_point[at]} for at in terminals]
        reach = {self.classes.find(port) for port in self.reached(nodes & (tags - by_point.keys()))}
        if len(terminals) >= _RUN and not _stands(ends, self.pairs, read=bool(nodes & read), reach=reach):
            return own, "where no conductor runs"
        return None


def _page_pieces(
    net: Netlist, page: Id[Page], classes: UnionFind[str], pairs: _Pairs, by_root: dict[object, dict[str, None]]
) -> list[tuple[list[str], str]]:
    """The ports of each piece of one page whose ink or tags join classes no conductor joins, or ports of two nets, with what is missing."""
    one = _PageRead(net, page, classes, pairs, by_root)
    part, by_point, tags = one.part, one.by_point, _tags(net, page)
    read = set(part.powers.values()) | {at for where, at in (*net.lanes.joined, *net.lanes.bare) if where == page}
    pieces = _pieces(part, set(by_point))
    pieces += [({at}, {at}) for at in tags & by_point.keys() if not any(at in nodes for _, nodes in pieces)]  # a tag on a port with no ink
    found = (one.judge(terminals, nodes, tags, read) for terminals, nodes in pieces)
    return list({(frozenset(ports), why): (ports, why) for ports, why in filter(None, found)}.values())  # both ends of a tag pair: one finding


def ink_without_conductor(model: Model, net: Netlist) -> tuple[Finding, ...]:
    """One INK_WITHOUT_CONDUCTOR per drawn run or cluster that joins classes no conductor of the model joins (CONDUCTOR-INK)."""
    classes = UnionFind()
    for a, b in (*net.joins, *port_joins(model)):  # a part's own joins (`joins =`) are one pin, as a symbol node is, when one net
        if net.nets.get(a.value) == net.nets.get(b.value):
            classes.union(a.value, b.value)
    pairs = _pairs(model, net, classes)
    by_root: dict[object, dict[str, None]] = defaultdict(dict)
    for port, places in net.placed.items():
        for place in places:
            by_root[net.union.find(place)][port] = None
    return tuple(_finding(model, net, page, ports, why) for page in net.pages for ports, why in _page_pieces(net, page, classes, pairs, by_root))
