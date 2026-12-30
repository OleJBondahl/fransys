"""The netlist the `Drawing`s of a set draw, read from geometry alone (DRAWN-NETLIST, el-0052).

A page's wires, junction dots and port points give a strict point graph (`page_graph`); a reference
marker joins its partner's page node. A port is reached when a wire end, a dot or a marker stands
on its point. Net identity is the model's: the first port's value of `net_of`, never a wire label.
"""

from collections import defaultdict
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any

from electrical_symbols import is_mating_port
from fransys_layout.core import PageGraph, page_graph
from fransys_layout.drawing import port_points
from fransys_model.derive import (
    build_indexes,
    conductor_ends,
    function_scopes,
    is_bridge,
    mate_pairs,
    port_function,
    set_unit,
)
from fransys_model.kernel import UnionFind
from fransys_model.layout import DrawingSet, Page, layout_of

from .drawn_identity import inked
from .drawn_ids import core_symbol_id, symbol_id
from .drawn_lanes import Lanes, join_lanes
from .drawn_power import POWER_KEYS, join_power, port_nets
from .drawn_printed import declared_marks
from .drawn_references import join_references
from .placement_ids import pin_names, symbol_ids
from .placement_joins import node_joins
from .placement_pins import mating_face
from .placement_views import MARKER_KEYS
from .write_texts import symbol_keys

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

    from electrical_symbols import Library
    from fransys_layout.drawing import Drawing, DrawnSymbol
    from fransys_model.kernel import Id, Model
    from fransys_model.layout import LinkMarker
    from fransys_model.vocab import Terminal

    from .placement_kit import PickKey, SymbolKit

__all__ = ["Netlist", "PagePart", "drawn_netlist", "page_part", "pin_owner", "port_classes"]

XY = tuple[int, int]
type _Key = tuple[Any, ...]  # a page and its point, plus the other end of an edge at a port point
DOT = "junction-dot"


@dataclass(frozen=True)
class PagePart:
    """One page: its drawing, port points (by port value), graph, node set, anchors, power symbols points."""

    drawing: Drawing
    ports: frozendict[str, XY]
    graph: PageGraph
    nodes: frozenset[XY]
    anchors: frozenset[XY]
    powers: frozendict[str, XY] = field(default_factory=frozendict)
    mating: frozendict[str, XY] = field(default_factory=frozendict)


@dataclass(frozen=True)
class Netlist:
    """The pages' parts, one union of all nodes, each port's drawn points (a copy adds one) and the node of each marker read back, by record id.

    `joins` are the port pairs the kit maps onto one node of one symbol (`node_joins`); P1 of CP-S2c-2 reads them too.
    """

    pages: frozendict[Id[Page], PagePart]
    union: UnionFind[tuple[Id[Page], XY]]
    placed: frozendict[str, tuple[tuple[Id[Page], XY], ...]]
    ids: frozendict[str, Id[Terminal]]
    markers: frozendict[str, tuple[Id[Page], XY]]
    records: frozendict[str, LinkMarker]
    library: Library
    joins: tuple[tuple[Id[Terminal], Id[Terminal]], ...] = ()
    live: frozenset[object] = frozenset()
    home: frozendict[str, frozenset[Id[Page]]] = field(default_factory=frozendict)
    owners: frozendict[str, str] = field(default_factory=frozendict)
    texted: frozenset[str] = frozenset()
    named: frozenset[tuple[str, str]] = frozenset()  # (port, far stand pin): the replica prints where the far power symbol stands
    skipped: frozenset[str] = frozenset()  # ports of a set whose layout failed: no drawing, not expected drawn (KI-779)
    lanes: Lanes = field(default_factory=Lanes)
    nets: frozendict[str, str] = field(default_factory=frozendict)
    marks: frozendict[str, str] = field(default_factory=frozendict)
    keys: frozendict[str, PickKey] = field(default_factory=frozendict)  # drawn symbol id -> its kit key, for the tag reader
    alone: frozenset[tuple[Id[Page], str]] = frozenset()  # (page, drawn symbol) alone in its run: it prints its full tag
    titles: frozendict[str, str] = field(default_factory=frozendict)  # frame id -> its title
    strips: tuple[tuple[Id[Page], str, str], ...] = ()  # one per run that owes a strip tag: page, strip, a drawn terminal of it
    unreadable: tuple[tuple[Id[Page], Id[LinkMarker], str], ...] = ()
    opened: frozendict[tuple[Id[Page], XY], frozenset[_Key]] = field(default_factory=frozendict)  # `_opened`; empty for a hand-built netlist

    def reached(self, port: str) -> bool:
        """True when a wire end, a dot or a marker stands on a point of the port."""
        return any(at in self.pages[page].nodes for page, at in self.placed[port])

    def at_home(self, port: str) -> list[tuple[Id[Page], XY]]:
        """The port's drawn points on the pages of its own scope: its copies are left out."""
        return [(page, at) for page, at in self.placed.get(port, ()) if page in self.home.get(port, ())]

    def roots(self, port: str) -> set[object]:
        """The components with a wire end, a dot or a marker that hold a point of the port."""
        return {self.union.find(place) for place in self.placed[port]} & self.live

    def net(self, port: str) -> str:
        """The physical net of the port, spelled as `Net.id` is (`net_key`)."""
        return self.nets[port]


def is_marker(symbol: DrawnSymbol) -> bool:
    """True for a reference marker: a symbol of a marker key (`MARKER_KEYS`, the key `readability` counts by), whatever net text it carries."""
    return symbol.key in MARKER_KEYS


def pin_owner(model: Model, kit: SymbolKit) -> dict[str, dict[str, Id[Terminal]]]:
    """Each drawn symbol's ports by its pin name: the symbol's pins are joined by the symbol itself."""
    by: dict[str, dict[str, Id[Terminal]]] = defaultdict(dict)
    for port, pin in pin_names(model, kit, symbol_ids(model, kit)).items():
        by[symbol_id("layout", "core", "drawn_symbol", pin.sym)][pin.pin] = port
    return by


def _port_map(
    drawing: Drawing, by: Mapping[str, Mapping[str, Id[Terminal]]], library: Library
) -> tuple[dict[str, XY], frozenset[XY], dict[str, XY], dict[str, XY]]:
    """The model ports' points, each symbol's own port points, and the power symbols' by port."""
    found: dict[str, XY] = {}
    powers: dict[str, XY] = {}
    anchors: set[XY] = set()
    mating: dict[str, XY] = {}
    for symbol in drawing.symbols:
        names = by.get(symbol.id, {})
        points = {} if is_marker(symbol) else {pin: at for at, pin in port_points(symbol, library)}
        mating |= {names[pin].value: points[mate] for pin, mate in mating_face(points).items() if pin in names}
        for at, pin in ((at, pin) for pin, at in points.items() if not is_mating_port(pin)):
            anchors.add(at)
            if symbol.key in POWER_KEYS and symbol.ports:
                powers.setdefault(symbol.ports[0], at)
            if pin in names:
                found[names[pin].value] = at
    return found, frozenset(anchors), powers, mating


def page_part(drawing: Drawing, by: Mapping[str, Mapping[str, Id[Terminal]]], library: Library) -> PagePart:
    """The port points and the wire graph of one page's `drawing`."""
    ports, anchors, powers, mating = _port_map(drawing, by, library)
    dots = {(s.x, s.y) for s in drawing.symbols if s.key == DOT}
    graph = page_graph([w.points for w in drawing.wires], dots, list(ports.values()))
    marks = {(s.x, s.y) for s in drawing.symbols if is_marker(s)}
    held = set(ports.values())
    met = {p for port, at in mating.items() if at in held for p in (at, ports[port])}  # two connectors that touch (MATE-TOUCHING)
    nodes = {p for edge in graph.edges for p in edge} | graph.joints | (marks & {*ports.values(), *mating.values()}) | met
    return PagePart(drawing, frozendict(ports), graph, frozenset(nodes), anchors | dots, frozendict(powers), frozendict(mating))


def join_pages(pages: Mapping[Id[Page], PagePart], ends: dict[_Key, list[_Key]] | None = None) -> UnionFind[Any]:
    """One union of every page's wire edges; with `ends`, each edge keeps an end of its own at a port point, listed there (R6480)."""
    union: UnionFind[Any] = UnionFind()
    for page, part in pages.items():
        ports = set() if ends is None else set(part.ports.values())
        for edge in part.graph.edges:
            a, b = tuple(edge)
            keys = [(page, at, other) if at in ports else (page, at) for at, other in ((a, b), (b, a))]
            union.union(*keys)
            if ends is not None:
                for key in keys:
                    ends[key[:2]].append(key)
        for port, at in part.mating.items():
            if port in part.ports:
                union.union((page, at), (page, part.ports[port]))
    return union


def port_classes(pairs: Iterable[tuple[Id[Terminal], Id[Terminal]]]) -> UnionFind[str]:
    """The port values each pair makes one, as `Netlist.joins` does the ports of one symbol node."""
    groups: UnionFind[str] = UnionFind()
    for a, b in pairs:
        groups.union(a.value, b.value)
    return groups


def _opened(net: Netlist, made: Iterable[tuple[_Key, _Key]]) -> frozendict[tuple[Id[Page], XY], frozenset[_Key]]:
    """Each port point's pieces where no wire joins another through a port; the ports of one `Netlist.joins` group are one end (R6480)."""
    ends: dict[_Key, list[_Key]] = defaultdict(list)
    through = join_pages(net.pages, ends)
    for first, second in made:
        through.union(first, second)
    live = {through.find(key) for page, part in net.pages.items() for at in part.nodes for key in ((page, at), *ends.get((page, at), ()))}
    joined = port_classes(net.joins)
    held: dict[tuple[str, Id[Page]], set[_Key]] = defaultdict(set)
    for port, places in net.placed.items():
        for place in places:
            held[joined.find(port), place[0]].update(through.find(k) for k in (place, *ends.get(place, ())))
    return frozendict({place: frozenset(held[joined.find(port), place[0]] & live) for port, places in net.placed.items() for place in places})


def _bridges(model: Model) -> tuple[tuple[Id[Terminal], Id[Terminal]], ...]:
    """The two ports of each declared bridge: the terminal table joins them, they draw no ink (R1009, R2079 G2)."""
    held = (c for cs in build_indexes(model).conductors_by_port.values() for c in cs if is_bridge(model, c))
    return tuple(dict.fromkeys(conductor_ends(model, c) for c in held))


def _link(net: Netlist) -> list[tuple[_Key, _Key]]:
    """Join, page by page, the two points of each joined pair: the symbol holds its pins at one node (R685, CP-S2c-1)."""
    pairs: list[tuple[_Key, _Key]] = []
    for a, b in net.joins:
        there = dict(net.placed.get(b.value, ()))
        pairs.extend(((page, at), (page, there[page])) for page, at in net.placed.get(a.value, ()) if page in there)
    for first, second in pairs:
        net.union.union(first, second)
    return pairs


def _placed(pages: Mapping[Id[Page], PagePart]) -> frozendict[str, tuple[tuple[Id[Page], XY], ...]]:
    """Every drawn point of each port, in page order: a terminal copy adds one."""
    placed: dict[str, list[tuple[Id[Page], XY]]] = defaultdict(list)
    for page, part in pages.items():
        for port, at in part.ports.items():
            placed[port].append((page, at))
    return frozendict({port: tuple(points) for port, points in placed.items()})


def _homes(model: Model, ids: Mapping[str, Id[Terminal]], placed: Mapping[str, object]) -> frozendict[str, frozenset[Id[Page]]]:
    """The pages of each placed port's own scope: `function_scopes` gives it first, a page's scope is its set's (unit, place)."""
    sets = layout_of(model, DrawingSet)
    scope_pages: dict[object, set[Id[Page]]] = defaultdict(set)
    for page in layout_of(model, Page).values():
        drawing_set = sets[page.drawing_set]
        scope_pages[set_unit(drawing_set), drawing_set.location].add(page.id)
    found: dict[str, frozenset[Id[Page]]] = {}
    for port in placed:
        function = port_function(model, ids[port])
        found[port] = frozenset(scope_pages[function_scopes(model, function)[0]]) if function is not None else frozenset()
    return frozendict(found)


def drawn_netlist(
    model: Model,
    kit: SymbolKit,
    drawings: Mapping[Id[Page], Drawing],
    links: Iterable[LinkMarker] | Sequence[LinkMarker],
    library: Library,
) -> Netlist:
    """The `Netlist` of `drawings`; `links` are the marker records the drawings stand for."""
    by = pin_owner(model, kit)
    keyed = symbol_keys(model, kit)
    ids = frozendict({p.value: p for pins in by.values() for p in pins.values()})
    pages = frozendict({page: page_part(inked(drawing, library), by, library) for page, drawing in drawings.items()})
    union = join_pages(pages)
    records = frozendict({m.id.value: m for m in links})
    read = join_references(
        model, pages, library, union, frozenset(p for _, a, b in mate_pairs(model) for p in ((a.value, b.value), (b.value, a.value)))
    )
    placed = _placed(pages)
    nets = frozendict(port_nets(model, ids))
    lanes = join_lanes(union, pages, read, nets)
    found = Netlist(
        pages,
        union,
        placed,
        ids,
        frozendict(read.markers),
        records,
        library,
        home=_homes(model, ids, placed),
        owners=frozendict({p.value: sym for sym, pins in by.items() for p in pins.values()}),
        lanes=lanes,
        nets=nets,
        marks=frozendict(declared_marks(drawings, by, library)),
        keys=frozendict({core_symbol_id(sym): key for sym, key in keyed.items()}),
        unreadable=read.faults,
        joins=(*node_joins(kit, library), *_bridges(model)),
    )
    made = (*read.pairs, *lanes.pairs, *_link(found), *join_power(found, model))  # every join after the wires
    live = frozenset(union.find((page, at)) for page, part in pages.items() for at in part.nodes)
    return replace(found, live=live, opened=_opened(found, made))
