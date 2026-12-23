"""The series-parallel structure of the drawn wiring, one tree per region (SERIES-PARALLEL SP1).

A symbol is an edge from its input end (its N pins) to its output end (its S pins). The nets of
one end join it to every end they meet, as one node. A connector box has one end per pin. Rails, open ends and hubs end a region.
"""

lazy from collections.abc import Mapping, Sequence

from fransys_model.derive.facts.drawn_closure import drawn_physical_nets
from fransys_model.derive.facts.item_of_port import item_of_port
from fransys_model.derive.kinds import only_connectors
from fransys_model.derive.order import series_part_key
from fransys_model.derive.power import port_power_kind
from fransys_model.derive.printed_power import port_power_text
from fransys_model.derive.rows_series_parallel import SeriesParallel, SeriesRow
from fransys_model.derive.series_parallel_cut import cut
from fransys_model.derive.series_parallel_cut import root as _root
from fransys_model.derive.series_parallel_reduce import SINK, SOURCE, reduce_region
from fransys_model.derive.stands import power_identity, stands
from fransys_model.layout import Side
from fransys_model.vocab import PowerKind
from fransys_model.vocab.tables import terminals
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab.core import Terminal

__all__ = ["series_parallel"]

type End = tuple[str, Side]
type Ends = Mapping[Id[Terminal], End]
type Node = tuple[Id[Terminal], ...]
type Leg = tuple[str, int, int]
type Raw = tuple[str, int | None, int | None]
_HUB = 2  # a symbol wired by more pin groups than its two ends is a hub (SP1)
_FLOW = (Side.N, Side.S)


def series_parallel(model: Model, ends: Ends) -> SeriesParallel:
    """Each region's series in signal direction, and the symbols of each region that is no tree.

    `ends` maps each drawn port to its symbol key and the side it leaves by: N is the input end,
    S the output end, E and W neither. A net on a rail joins nothing. A symbol whose wired pins
    span more than two functions is a hub: it ends a region and is in none. An end on a rail, on
    no wire or on a hub, and a node no symbol enters or leaves, is the region's source or sink.
    Rail ends of two potentials, or a rail end and one off a rail, are two nodes: such a region is a non-series-parallel region, never a Parallel.
    """
    nets = _wiring(model, ends)
    hubs = _hubs(model, ends, nets)
    regions: list[SeriesRow] = []
    non_series_parallel: list[tuple[str, ...]] = []
    node, stops = _nodes(pins := _pin_ends(model, ends), nets, hubs)
    rails = _rails_by_end(model, pins)
    symbol = {pins[port][0]: ends[port][0] for port in pins}  # a box pin's leaf names its box
    for group in (part for found in _regions(_raw(node, stops), stops) for part in cut(found, stops) if len(part) > 1):
        legs = _legs(group, stops)
        part = None if _two_rails(rails, legs) else reduce_region([(u, v, leaf) for leaf, u, v in legs])
        if part is None:
            non_series_parallel.append(tuple(dict.fromkeys(symbol[leaf] for leaf, _, _ in legs)))
        else:
            regions.append(part if isinstance(part, SeriesRow) else SeriesRow(parts=(part,)))
    return SeriesParallel(regions=tuple(regions), non_series_parallel=tuple(non_series_parallel))


def _pin_ends(model: Model, ends: Ends) -> dict[Id[Terminal], End]:
    """`ends` with each pin of a connector box as an end of its own: the box joins no two pins (R5572)."""
    boxed = {port: (f"{leaf}:{port}", side) for port, (leaf, side) in ends.items() if only_connectors(model, item_of_port(model, port))}
    return {**ends, **boxed}


def _wiring(model: Model, ends: Ends) -> list[Node]:
    """The drawn ports of each drawn net (no bridge joins) that joins two symbols or more; a net in `stands` is a rail."""
    rail = stands(model)
    out: list[Node] = []
    for net in drawn_physical_nets(model):
        drawn = tuple(p for p in net.ports if p in ends)
        joins = len({ends[p][0] for p in drawn}) > 1
        if joins and not any(p in rail for p in net.ports):
            out.append(drawn)
    return out


def _hubs(model: Model, ends: Ends, nets: Sequence[Node]) -> frozenset[str]:
    """The symbols whose wired ports belong to more than two functions."""
    table = terminals(model)
    groups: dict[str, set[object]] = {}
    for net in nets:
        for port in net:
            groups.setdefault(ends[port][0], set()).add(table[port].function)
    return frozenset(leaf for leaf, found in groups.items() if len(found) > _HUB)


def _nodes(ends: Ends, nets: Sequence[Node], hubs: frozenset[str]) -> tuple[dict[End, int], set[int]]:
    """Each wired end of a symbol that is no hub to its node, and the nodes that meet a hub."""
    parent: dict[End, End] = {}
    met: list[tuple[list[End], bool]] = []
    for net in nets:
        flow = list(dict.fromkeys(ends[p] for p in net if _flows(ends[p], hubs)))
        met.append((flow, any(ends[p][0] in hubs for p in net)))
        for end in flow[1:]:
            parent[_root(parent, end)] = _root(parent, flow[0])
    return _labelled(parent, met)


def _labelled(parent: dict[End, End], met: Sequence[tuple[list[End], bool]]) -> tuple[dict[End, int], set[int]]:
    """Each end's node number, first met first, and the nodes on a net that meets a hub."""
    label: dict[End, int] = {}
    node: dict[End, int] = {}
    stops: set[int] = set()
    for flow, at_hub in met:
        for end in flow:
            node[end] = label.setdefault(_root(parent, end), len(label))
        if at_hub and flow:
            stops.add(node[flow[0]])
    return node, stops


def _flows(end: End, hubs: frozenset[str]) -> bool:
    return end[0] not in hubs and end[1] in _FLOW


def _raw(node: Mapping[End, int], stops: set[int]) -> list[Raw]:
    """Each symbol from its input node to its output node; an end on a hub keeps its node, one on no wire is None."""
    raw: list[Raw] = []
    for leaf in sorted({end[0] for end in node}, key=series_part_key):
        u, v = node.get((leaf, Side.N)), node.get((leaf, Side.S))
        if (None if u in stops else u) != (None if v in stops else v):
            raw.append((leaf, u, v))
    return raw


def _regions(raw: Sequence[Raw], stops: set[int]) -> list[list[Raw]]:
    """The symbols joined by a node, a region of two symbols or more each, by first symbol."""
    parent: dict[int, int] = {}
    for _, u, v in raw:
        if u is not None and v is not None and u not in stops and v not in stops:
            parent[_root(parent, u)] = _root(parent, v)
    groups: dict[object, list[Raw]] = {}
    for leaf, u, v in raw:
        end = u if u is not None and u not in stops else (None if v in stops else v)
        key = leaf if end is None else _root(parent, end)
        groups.setdefault(key, []).append((leaf, u, v))
    return [g for g in groups.values() if len(g) > 1]


def _rails_by_end(model: Model, ends: Ends) -> dict[End, frozenset[object]]:
    """The potentials each symbol end's pins print; an end with no pin on a rail is absent, so a rail end differs from every end off a rail."""
    found: dict[End, set[object]] = {}
    for port, end in ends.items():
        if (kind := port_power_kind(model, port)) is not PowerKind.NONE:
            found.setdefault(end, set()).add(power_identity(model, port, kind, port_power_text(model, port)))
    return {end: frozenset(rails) for end, rails in found.items()}


def _two_rails(rails: Mapping[End, frozenset[object]], legs: Sequence[Leg]) -> bool:
    """Whether the region's source or sink holds ends on two rails, or on a rail and off one: a Parallel joins members at the same two nodes (SP1)."""
    empty = frozenset[object]()
    for node, side in ((SOURCE, Side.N), (SINK, Side.S)):
        if len({rails.get((leaf, side), empty) for leaf, u, v in legs if (u, v)[side is Side.S] == node}) > 1:
            return True
    return False


def _legs(raw: Sequence[Raw], stops: set[int]) -> list[Leg]:
    """Each symbol of one region as an edge; a node no symbol enters or leaves, or a hub's, is SOURCE or SINK."""
    into = {v for _, _, v in raw}
    out_of = {u for _, u, _ in raw}
    return [
        (
            leaf,
            SOURCE if u is None or u in stops or u not in into else u,
            SINK if v is None or v in stops or v not in out_of else v,
        )
        for leaf, u, v in raw
    ]
