"""The drawn closure: the groups and nets a drawing joins, from `drawn_conductors` (model-0435).

Above `power` in the import order: which conductors a drawing leaves out can depend on a net's kind.
"""

lazy from collections.abc import Collection, Iterable, Sequence

from fransys_model.derive.facts.closure import PhysicalNet, _physical, board_nets, joined_nets, link_groups, required_groups
from fransys_model.derive.facts.components import components
from fransys_model.derive.facts.conductor_facts import conductor_ends
from fransys_model.derive.facts.item_of_port import item_of_port
from fransys_model.derive.facts.junctions import junction_at
from fransys_model.derive.facts.mates import mate_pairs
from fransys_model.derive.facts.roles import function_role
from fransys_model.derive.indexes import build_indexes
from fransys_model.derive.order import conductors_by_line, port_groups_in_order
from fransys_model.derive.power import drawn_conductors, is_rail_terminal
from fransys_model.kernel import DIGEST_CACHE_SIZE, Id, Model, digest_cached
from fransys_model.vocab.tables import conductors
lazy from fransys_model.vocab.connectivity import Conductor
lazy from fransys_model.vocab.core import Terminal

__all__ = ["drawn_conductors_of", "drawn_groups", "drawn_net_of", "drawn_physical_nets", "drawn_pieces"]


def _all_rail(model: Model, group: tuple[Id[Terminal], ...]) -> bool:
    """Whether every port of `group` is on a rail terminal, which draws no symbol: the rail's power symbol stands for its pins."""
    return all(is_rail_terminal(model, item_of_port(model, p)) for p in group)


@digest_cached(DIGEST_CACHE_SIZE)
def drawn_groups(model: Model) -> tuple[tuple[Id[Terminal], ...], ...]:
    """`required_groups` less what a drawing draws no wire for: what a drawing must join.

    Left out: each conductor `drawn_conductors` omits (a bridge, in the terminal table), each group no drawn conductor
    ends in (a join inside a part), each group wholly on rail terminals (the power symbol stands for them).
    A board's trace has no conductor and stays: it is routed like any net, with the reference fallback.
    A junction's terminal is its pin, so the wire between a pin and its own junction joins nothing.
    """
    groups, wires, drawn = required_groups(model), tuple(conductors(model)), drawn_conductors(model)
    by_port = build_indexes(model).conductors_by_port
    kept = (*(g for g, c in zip(groups, wires, strict=False) if c in drawn), *groups[len(wires) :])
    traces = {*board_nets(model), *((a, b) for _, a, b in mate_pairs(model))}  # a mate is drawn though no conductor ends in it
    found = (g for g in kept if (g in traces or any(c in drawn for p in g for c in by_port.get(p, ()))) and not _all_rail(model, g))
    at_pins = ((g, tuple(dict.fromkeys(junction_at(model, p) for p in g))) for g in found)
    return port_groups_in_order(model, (pins for g, pins in at_pins if pins == g or len(pins) > 1))


@digest_cached(DIGEST_CACHE_SIZE)
def drawn_physical_nets(model: Model) -> tuple[PhysicalNet, ...]:
    """The nets a drawing draws wires for: `drawn_groups` less the conductive links, so a bridge joins nothing.

    A link's ports stand on two nets: a pole in series sits between them, as its conductors run.
    A terminal function's link stays, a strip terminal or a panel receptacle: its ports draw as one node.
    A junction's terminal is drawn at its pin, so it stands on no net of its own.
    """
    return tuple(net for net in joined_nets(model, _wired(model)) if junction_at(model, net.ports[0]) == net.ports[0])


@digest_cached(DIGEST_CACHE_SIZE)
def _wired(model: Model) -> tuple[tuple[Id[Terminal], ...], ...]:
    """The groups `drawn_physical_nets` joins: `drawn_groups` less the conductive links of a function that is no terminal."""
    links = {frozenset(g.ports) for g in link_groups(model, _physical) if not function_role(model, g.function).terminal}
    return tuple(g for g in drawn_groups(model) if frozenset(g) not in links)


def drawn_pieces(
    model: Model, ports: Iterable[Id[Terminal]], joins: Iterable[Sequence[Id[Terminal]]] = (), *, inner: Collection[Sequence[Id[Terminal]]]
) -> tuple[tuple[Id[Terminal], ...], ...]:
    """`ports` split into the pieces they join among themselves: what one drawing set may join with a wire.

    Each group `drawn_physical_nets` joins counts by its ends among `ports`; one end there joins nothing.
    `joins` are the groups the caller's drawing holds at one point (a symbol's node, a bridge). A port nothing reaches is a piece alone.
    `inner` (`inner_wires`) are the groups its drawing leaves out: a unit's inner wire.
    """
    held = frozenset(ports)
    mates = {frozenset((a, b)) for _, a, b in mate_pairs(model)}
    inside = (tuple(p for p in g if p in held) for g in _wired(model) if g not in inner and frozenset(g) not in mates)
    return tuple(piece for piece in (tuple(p for p in found if p in held) for found in components(held, (*inside, *joins))) if piece)


@digest_cached(DIGEST_CACHE_SIZE)
def _drawn_by_port(model: Model) -> frozendict[Id[Terminal], PhysicalNet]:
    return frozendict({port: net for net in drawn_physical_nets(model) for port in net.ports})


def drawn_net_of(model: Model, port: Id[Terminal]) -> PhysicalNet | None:
    """The drawn net containing `port` (`net_of` less the bridges), or `None` for a port in no drawn net.

    A bridge joins two nets in `net_of` and none here, so a net a model bundle names by one of its ports
    is this net, not the electrical net `net_of` returns.
    """
    return _drawn_by_port(model).get(port)


def drawn_conductors_of(model: Model, port: Id[Terminal]) -> tuple[Id[Conductor], ...]:
    """The `drawn_conductors` that connect `port`'s drawn net (`drawn_net_of`), by source line; empty for an id in no drawn net."""
    net = drawn_net_of(model, port)
    held = frozenset(net.ports) if net else frozenset()
    return conductors_by_line(model, (c for c in drawn_conductors(model) if all(junction_at(model, p) in held for p in conductor_ends(model, c))))
