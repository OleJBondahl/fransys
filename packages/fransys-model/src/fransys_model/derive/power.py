"""What a physical net is on the drawing: supply, ground, protective earth or none (model-0117)."""

from functools import partial

from fransys_model.derive.facts.closure import PhysicalNet, joined_nets, net_of, terminal_groups
from fransys_model.derive.facts.conductor_facts import conductor_ends, is_bridge
from fransys_model.derive.facts.house_settings import export_form_of
from fransys_model.derive.facts.item_of_port import item_of_port
from fransys_model.derive.facts.item_predicates import terminal_items
from fransys_model.derive.facts.net_facts import declared_nets_of, is_earth_net, net_potential
from fransys_model.derive.facts.potentials import on_pe_net, physical_potentials
from fransys_model.derive.facts.roles import is_pe_port
from fransys_model.derive.facts.same_pin import same_pin
from fransys_model.derive.facts.supply_sources import supplies_by_potential
from fransys_model.derive.indexes import build_indexes
from fransys_model.elecdef import ConductorMark, Current
from fransys_model.kernel import DIGEST_CACHE_SIZE, Id, Model, digest_cached
from fransys_model.vocab import Item, Node, PowerKind, Terminal
from fransys_model.vocab.tables import conductors, nodes, rail_groups, supply_of_potential
lazy from fransys_model.vocab.connectivity import Conductor, RailGroup

from .order_ladder import rail_groups_in_order

_WIRE_PORTS = 2  # a physical net of this many ports is one wire, not a rail


def _potential_kind(model: Model, potential: str) -> PowerKind:
    """A DC rail's kind: supply where any supply states it L-, else by `max_v`, 0 V ground; an AC or unsupplied one `NONE`."""
    if any(s.rails[potential].mark is ConductorMark.L_MINUS for s in supplies_by_potential(model).get(potential, ())):
        return PowerKind.SUPPLY
    supply = supply_of_potential(model, potential)
    if supply is None or supply.current is not Current.DC:
        return PowerKind.NONE
    return PowerKind.GROUND if supply.rails[potential].max_v == 0 else PowerKind.SUPPLY


@digest_cached(DIGEST_CACHE_SIZE)
def power_nets(model: Model) -> frozendict[Id[Terminal], PhysicalNet]:
    """Each port's power net: joined through no part's link but on protective earth; the rail and the potential are read on it."""
    nets = joined_nets(model, terminal_groups(model, partial(on_pe_net, model)))
    return frozendict({port: net for net in nets for port in net.ports})


@digest_cached(DIGEST_CACHE_SIZE)
def wire_pieces(model: Model) -> tuple[PhysicalNet, ...]:
    """The ports one wire, terminal link or mate joins, never a bridge but one between two flagged rail terminals (POWER, R3641).

    The one reader of "joined by wires" for power: a rail is declared, so its terminals are one rail.
    """
    groups, wires = terminal_groups(model, partial(on_pe_net, model)), conductors(model)
    kept = [g for g, c in zip(groups, wires, strict=False) if not is_bridge(model, c) or is_rail_bond(model, c)]
    return joined_nets(model, [*kept, *groups[len(wires) :]])


@digest_cached(DIGEST_CACHE_SIZE)
def _piece_first(model: Model) -> frozendict[Id[Terminal], Id[Terminal]]:
    """Each port's wire piece, as the piece's first port."""
    return frozendict({port: piece.ports[0] for piece in wire_pieces(model) for port in piece.ports})


_MARK_KINDS = frozendict(
    {
        ConductorMark.L1: PowerKind.SUPPLY,
        ConductorMark.L2: PowerKind.SUPPLY,
        ConductorMark.L3: PowerKind.SUPPLY,
        ConductorMark.N: PowerKind.SUPPLY,
        ConductorMark.L_PLUS: PowerKind.SUPPLY,
        ConductorMark.L_MINUS: PowerKind.SUPPLY,
        ConductorMark.M: PowerKind.GROUND,
        ConductorMark.PE: PowerKind.PE,
    }
)


@digest_cached(DIGEST_CACHE_SIZE)
def _port_rails(model: Model) -> frozendict[Id[Terminal], RailGroup]:
    """Each flagged rail terminal's port, and each pin a wire ties to one (RAIL-CLOSURE): that terminal's group (R5180).

    A pin tied to terminals of two groups takes the first by ladder order.
    """
    index = build_indexes(model)
    own: dict[Id[Terminal], RailGroup] = {}
    for group in rail_groups_in_order(model, rail_groups(model).values()):
        for function in (f for t in group.terminals for f in index.functions_by_item.get(t, ())):
            for port in index.ports_by_function.get(function, ()):
                own.setdefault(port, group)
    tied = dict(own)
    for port, group in own.items():
        for conductor in (c for c in index.conductors_by_port.get(port, ()) if not is_bridge(model, c)):
            for end in conductor_ends(model, conductor):
                tied.setdefault(end, group)
    return frozendict(tied)


@digest_cached(DIGEST_CACHE_SIZE)
def _untied_rails(model: Model) -> frozendict[Id[Terminal], RailGroup]:
    """Each power net holding a rail terminal, by its first port: the rail of a pin no wire ties to a terminal, first by ladder order."""
    found: dict[Id[Terminal], RailGroup] = {}
    for port, group in _port_rails(model).items():
        if (net := power_nets(model).get(port)) is not None:
            found.setdefault(net.ports[0], group)
    return frozendict(found)


@digest_cached(DIGEST_CACHE_SIZE)
def one_zero_volt(model: Model) -> bool:
    """Whether at most one physical net is a 0 V potential: a declared GROUND net or an `M` rail (POWER)."""
    named = ((net, net_potential(model, net.id)) for net in nodes(model).values())
    zero = [p for net, at in named if at is not None and _potential_kind(model, at) is PowerKind.GROUND for p in net.ports]
    zero += [p for p, group in _port_rails(model).items() if group.mark is ConductorMark.M]
    return len({net.ports[0] for p in zero if (net := net_of(model, p)) is not None}) <= 1


def rail_of(model: Model, port: Id[Terminal]) -> RailGroup | None:
    """The declared rail `port` stands on: its terminal's or its tied terminal's, else its power net's, else `None`."""
    if (rail := _port_rails(model).get(port)) is not None:
        return rail
    net = power_nets(model).get(port)
    return None if net is None else _untied_rails(model).get(net.ports[0])


def _agreed(kinds: set[PowerKind]) -> PowerKind:
    """The one kind `kinds` holds, else `NONE`."""
    return kinds.pop() if len(kinds) == 1 else PowerKind.NONE


def _piece_kind(model: Model, piece: PhysicalNet, whole: PhysicalNet) -> PowerKind:
    """The kind of wire `piece` of `whole`: `NONE` for a wire, else `PE`, else the rail's mark or the one potential's, read on the power net `whole`.

    A wire is a piece of two ports or a lone pin a bridge cut off `whole`.
    """
    cut_off = len(piece.ports) < _WIRE_PORTS and len(piece.ports) < len(whole.ports)
    if (len(piece.ports) == _WIRE_PORTS and not earth_lead(model, piece.ports)) or cut_off:
        return PowerKind.NONE
    if on_pe_net(model, piece.ports[0]):
        return PowerKind.PE
    if (rail := _untied_rails(model).get(whole.ports[0])) is not None:
        return _MARK_KINDS[rail.mark]
    potentials = tuple(physical_potentials(model, whole))
    return _potential_kind(model, potentials[0]) if len(potentials) == 1 else PowerKind.NONE


@digest_cached(DIGEST_CACHE_SIZE)
def _kinds(model: Model) -> frozendict[Id[Terminal], PowerKind]:
    """Each wire piece's `_piece_kind` by first port."""
    pieces = ((piece, power_nets(model).get(piece.ports[0])) for piece in wire_pieces(model))
    return frozendict({piece.ports[0]: _piece_kind(model, piece, whole) for piece, whole in pieces if whole is not None})


def earth_listed(model: Model, port: Id[Terminal]) -> bool:
    """Whether a declared earth net lists `port`: its own earth lead, drawn with no conductor (`d.earth`)."""
    return any(is_earth_net(model, net) for net in declared_nets_of(model, port))


def earth_lead(model: Model, ports: tuple[Id[Terminal], ...]) -> bool:
    """Whether `d.earth` lists a pin of `ports` and no drawn conductor reaches any of them: a lead alone, no wire (R5044)."""
    return any(earth_listed(model, p) for p in ports) and not any(has_drawn_end(model, p) for p in ports)


@digest_cached(DIGEST_CACHE_SIZE)
def _piece_ports(model: Model) -> frozendict[Id[Terminal], tuple[Id[Terminal], ...]]:
    """Each port's wire piece, as the piece's ports."""
    return frozendict({port: piece.ports for piece in wire_pieces(model) for port in piece.ports})


def _unflagged_pe_terminal_port(model: Model, port: Id[Terminal]) -> bool:
    """Whether `port` is a pin of an unflagged terminal on the PE net: it draws as a terminal with its wires, no earth symbol (R4001).

    A pin that `d.earth` lists and no drawn conductor reaches is no such pin: it draws its earth symbol (R5044).
    """
    item = item_of_port(model, port)
    on_terminal = item in terminal_items(model) and not is_rail_terminal(model, item) and on_pe_net(model, port)
    return on_terminal and not earth_lead(model, _piece_ports(model).get(port, (port,)))


@digest_cached(DIGEST_CACHE_SIZE)
def _wired_to_pe_terminal(model: Model) -> frozenset[Id[Terminal]]:
    """The PE-net pins that end a conductor to anything but a flagged rail terminal: that wire is drawn, so no earth symbol (R4001)."""
    ends = [conductor_ends(model, c) for c in conductors(model) if not is_bridge(model, c)]
    rail = {p for pair in ends for p in pair if is_rail_terminal(model, item_of_port(model, p))}
    return frozenset(
        p
        for one, other in ends
        for p, far in ((one, other), (other, one))
        if on_pe_net(model, p) and far not in rail and (p not in rail or _unflagged_pe_terminal_port(model, far))
    )


def port_power_kind(model: Model, port: Id[Terminal]) -> PowerKind:
    """The `PowerKind` of the wire piece of `port`; `NONE` when `port` is not in `model`.

    A load pin wired to a 24 V terminal gets the kind of that net though no `Node` lists it; a pin
    only a bridge joins to the rail gets none. Cost: O(1) once per model digest, like `port_rails`.
    """
    if _unflagged_pe_terminal_port(model, port) or port in _wired_to_pe_terminal(model):
        return PowerKind.NONE
    first = _piece_first(model).get(port)
    kind = PowerKind.NONE if first is None else _kinds(model).get(first, PowerKind.NONE)
    rail = _port_rails(model).get(port)
    return kind if rail is None or kind is PowerKind.NONE else _MARK_KINDS[rail.mark]


def power_kind(model: Model, net: Id[Node]) -> PowerKind:
    """The `PowerKind` of declared `net`, read from its physical net, never from its name.

    A physical net holding a net of class `PE` is `PE`, supplied or not.
    A flagged rail terminal and the pins tied to it take their mark instead. Otherwise its one potential is
    looked up in the supplies: a DC rail above or below 0 V is `SUPPLY`, a DC rail at 0 V is
    `GROUND`. An AC rail, a potential in no supply, no potential, or two potentials on one
    physical net are `NONE`, as is a net whose ports fall in physical nets of different kinds.
    A wire piece of two ports, terminal links counted and part links and bridges never, is `NONE`
    whatever its potential: a wire, not a rail; it keeps the potential.
    A DC supply that declares no 0 V rail leaves its 0 V net `NONE`: declare it.

    Raises:
        KeyError: `net` is not a declared `Node` of `model`.
    """
    declared = nodes(model)[net]
    return _agreed({port_power_kind(model, port) for port in declared.ports})


def net_whole_kind(model: Model, declared: Node) -> PowerKind:
    """The one kind of the power nets of declared `declared`, else `NONE`: what its text is read on, bridges and a wire a part cut off aside."""
    found = ((power_nets(model).get(port), net_of(model, port)) for port in declared.ports)
    return _agreed({_piece_kind(model, w, w) for w, phys in found if w and phys and not len(w.ports) <= _WIRE_PORTS < len(phys.ports)})


@digest_cached(DIGEST_CACHE_SIZE)
def _flagged(model: Model) -> frozenset[Id[Item]]:
    """The terminals of every declared `RailGroup`."""
    return frozenset(terminal for group in rail_groups(model).values() for terminal in group.terminals)


def is_rail_terminal(model: Model, terminal: Id[Item]) -> bool:
    """Whether `terminal` is a rail terminal: true exactly when its group carries the flag.

    A rail terminal draws no symbol: its pins show the rail's power symbol. An unflagged
    terminal, bridged or not, and any item that is not a terminal are `False`.
    """
    return terminal in _flagged(model)


def is_pe_pin(model: Model, port: Id[Terminal]) -> bool:
    """Whether `port` is a pin on the PE net, joined however (earth, bridge, strip run, cable core).

    Read from the net, not from `port_power_kind`: an unflagged PE terminal's pins are `NONE` there.
    A pin tied to a flagged rail terminal of another mark (an M rail bonded to PE) is that rail, not PE.
    A pin is PE only when its wire piece holds a PE pin or PE rail: an N pin bonded to PE shares the net, not the piece.
    The one home of which pin the hide-PE option leaves off the drawing sheets.
    """
    rails = _port_rails(model)
    if not on_pe_net(model, port) or (port in rails and rails[port].mark is not ConductorMark.PE):
        return False
    return any(is_pe_port(model, p) or (p in rails and rails[p].mark is ConductorMark.PE) for p in _piece_ports(model).get(port, (port,)))


def is_pe_conductor(model: Model, conductor: Id[Conductor]) -> bool:
    """Whether an end of `conductor` is a PE pin (`is_pe_pin`): hide-PE leaves the wire off with its pins."""
    return any(is_pe_pin(model, p) for p in conductor_ends(model, conductor))


def is_rail_bond(model: Model, conductor: Id[Conductor]) -> bool:
    """Whether both ends of `conductor` are flagged rail terminals: two rails of one potential bonded, a link and never a wire (R3310).

    The one home of "bond" for the drawing sheets; POWER leaves it off like a bridge.
    """
    return all(is_rail_terminal(model, item_of_port(model, p)) for p in conductor_ends(model, conductor))


@digest_cached(DIGEST_CACHE_SIZE)
def drawn_conductors(model: Model) -> frozenset[Id[Conductor]]:
    """The conductors a drawing may join: every one but a bridge or a rail bond (the terminal table carries bridges).

    With `[export] hide_pe` a PE conductor is left out too. The one source of what drawing reads; the list sites read `conductors` whole.
    """
    hide = export_form_of(model).hide_pe
    return frozenset(c for c in conductors(model) if not (is_bridge(model, c) or is_rail_bond(model, c) or (hide and is_pe_conductor(model, c))))


def has_drawn_end(model: Model, port: Id[Terminal]) -> bool:
    """Whether some conductor of `drawn_conductors` ends at `port`: a drawn wire reaches the pin.

    A bridge, a rail bond and (with `hide_pe`) a PE conductor are no drawn end; a mate is none.
    The one reader of "this pin has a wire on the drawing": a pin with none stands no power symbol (model-0500).
    """
    drawn = drawn_conductors(model)
    return any(c in drawn for p in same_pin(model, port) for c in build_indexes(model).conductors_by_port.get(p, ()))


def is_earthed_or_hidden(model: Model, port: Id[Terminal]) -> bool:
    """Whether `port` is connected whatever the sheets draw: `d.earth` lists it, or a PE conductor under `hide_pe` ends there."""
    drawn = drawn_conductors(model)
    ends = build_indexes(model).conductors_by_port.get(port, ())
    return earth_listed(model, port) or any(c not in drawn and not is_bridge(model, c) and not is_rail_bond(model, c) for c in ends)
