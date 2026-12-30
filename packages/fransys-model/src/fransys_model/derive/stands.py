"""Fact 5 (PLACEMENT-ENGINE 2.1): the pins that stand a power symbol, with no wire to the rail."""

from typing import TYPE_CHECKING
lazy from collections.abc import Collection, Sequence

from fransys_model.derive.connected_ports import boundary_rail_wires
from fransys_model.derive.facts.closure import port_rails
from fransys_model.derive.facts.components import components
from fransys_model.derive.facts.conductor_facts import conductor_ends
from fransys_model.derive.facts.house_settings import export_form_of
from fransys_model.derive.facts.item_of_port import item_of_port
from fransys_model.derive.facts.rail_source import rail_source_unit
from fransys_model.derive.facts.same_pin import same_pin
from fransys_model.derive.far_pins import far_pins, less_mate_ends
from fransys_model.derive.function_scopes import port_scopes
from fransys_model.derive.placement_reads import function_ports, port_function
from fransys_model.kernel import DIGEST_CACHE_SIZE, Id, Model, digest_cached
from fransys_model.vocab import PowerKind, Terminal
from fransys_model.vocab.tables import terminals
lazy from fransys_model.vocab.core import Function

from .power import drawn_conductors, earth_listed, has_drawn_end, is_pe_pin, is_rail_terminal, port_power_kind, rail_of, wire_pieces
from .printed_power import port_power_text

if TYPE_CHECKING:
    from collections.abc import Mapping

    from fransys_model.vocab.core import Unit

__all__ = ["drawn_stands", "hangs_on", "hidden_pins", "power_ends_split", "power_identity", "rail_drawn_by", "stands", "stands_among"]

type Identity = str | tuple[frozenset[str], Id[Unit] | None] | None
type Groups = tuple[tuple[Id[Terminal], ...], ...]


def power_identity(model: Model, port: Id[Terminal], kind: PowerKind, text: str | None) -> Identity:
    """What a power symbol of `kind` prints as one potential: its text for a supply or a rail, else rails and source for a ground, `PE` for earth.

    The one reader: `_rails` joins the ends of a conductor by it before layout, and the drawn-netlist reader joins symbols by it after.
    """
    if kind is PowerKind.SUPPLY or rail_of(model, port) is not None:
        return text
    return PowerKind.PE.name if kind is PowerKind.PE else (port_rails(model, port), rail_source_unit(model, port))


def _named(model: Model, kinds: Mapping[Id[Terminal], PowerKind], one: Id[Terminal], other: Id[Terminal]) -> bool:
    """Whether some set unit draws both ends and both print one potential: the symbols carry the conductor (R3699)."""
    ident = [(kinds[p], power_identity(model, p, kinds[p], port_power_text(model, p))) for p in (one, other)]
    return bool(port_scopes(model, one) & port_scopes(model, other)) and ident[0] == ident[1]


def _split(model: Model, kinds: Mapping[Id[Terminal], PowerKind]) -> Groups:
    """The stand pins of each group of conductors, joined by a shared port, that holds one no set draws as one potential."""
    ends = [conductor_ends(model, c) for c in drawn_conductors(model)]
    pairs = [(one, other) for one, other in ends if one in kinds and other in kinds]
    cut = {p for one, other in pairs if not _named(model, kinds, one, other) for p in (one, other)}
    return tuple(group for group in components((), pairs) if cut.intersection(group))


def _wired_to_rail_terminal(model: Model) -> set[Id[Terminal]]:
    """The pins whose conductor ends at a flagged rail terminal: only the stand draws that wire, so a split never takes the pin (R3871)."""
    ends = [conductor_ends(model, c) for c in drawn_conductors(model)]
    return {p for one, other in ends for p, far in ((one, other), (other, one)) if is_rail_terminal(model, item_of_port(model, far))}


@digest_cached(DIGEST_CACHE_SIZE)
def _rails(model: Model) -> tuple[frozendict[Id[Terminal], PowerKind], frozendict[Id[Terminal], tuple[Id[Terminal], ...]], Groups]:
    """The stands, per rail terminal port the stand pins of its wire piece (a piece with none is left out), and the split groups: the one walk."""
    wired = frozenset(p for w in boundary_rail_wires(model) for p in conductor_ends(model, w))
    kinds: dict[Id[Terminal], PowerKind] = {}
    drawn_by: dict[Id[Terminal], tuple[Id[Terminal], ...]] = {}
    for piece in wire_pieces(model):
        pins = [
            p
            for p in piece.ports
            if port_power_kind(model, p) is not PowerKind.NONE and p not in wired and not is_rail_terminal(model, item_of_port(model, p))
        ]
        kinds.update((p, port_power_kind(model, p)) for p in pins)
        drawn_by.update((p, tuple(pins)) for p in piece.ports if pins and is_rail_terminal(model, item_of_port(model, p)))
    split = _split(model, kinds)
    gone = {p for group in split for p in group} - _wired_to_rail_terminal(model)
    kept = {t: left for t, pins in drawn_by.items() if (left := tuple(p for p in pins if p not in gone))}
    return frozendict({p: k for p, k in kinds.items() if p not in gone}), frozendict(kept), split


def stands(model: Model) -> frozendict[Id[Terminal], PowerKind]:
    """Each port of a rail net, mapped to the net's `PowerKind`; a wire or a signal is absent.

    Built on `power.port_power_kind`, the one rail rule, so a two-port net is never a stand. A port
    of a rail terminal is absent: the terminal is not drawn (POWER). So is a port that ends a
    boundary rail wire: the wire is drawn to the terminal's replica, not also to a symbol (POWER).
    """
    return _rails(model)[0]


def rail_drawn_by(model: Model) -> frozendict[Id[Terminal], tuple[Id[Terminal], ...]]:
    """Each rail terminal port, mapped to the pins of its rail net that stand its power symbol (`stands`, whole).

    A flagged terminal draws as the power symbol at each device pin wired to it, so a pin in `drawn_stands` draws it.
    A port that ends a boundary rail wire is kept: its wire is drawn to the terminal's replica, and the inside pins stand its symbol.
    """
    return _rails(model)[1]


def power_ends_split(model: Model) -> Groups:
    """The pins of each group of power conductors that no drawing set draws as one potential: drawn as nets, never as symbols.

    Conductors that share a port are one group.
    A conductor is carried by symbols only when some set unit draws both ends under one `power_identity`.
    A pin whose conductor ends at a flagged rail terminal stays a stand beside it: the stand draws that wire.
    """
    return _rails(model)[2]


@digest_cached(DIGEST_CACHE_SIZE)
def drawn_stands(model: Model) -> frozendict[Id[Terminal], PowerKind]:
    """`stands` as a drawing sheet draws them: only where a drawn conductor ends or `d.earth` lists the pin.

    A pin no drawn conductor reaches stands no symbol. With `[export] hide_pe` the PE ports are left out too.
    `stands` itself stays whole for ratings, rail reach and series-parallel, which are not drawings.
    """
    hide = export_form_of(model).hide_pe
    return frozendict(
        {
            port: kind
            for port, kind in stands(model).items()
            if not (hide and kind is PowerKind.PE) and (has_drawn_end(model, port) or earth_listed(model, port))
        }
    )


@digest_cached(DIGEST_CACHE_SIZE)
def _wired_ports(model: Model) -> frozenset[Id[Terminal]]:
    """Each port a drawn conductor ends at."""
    return frozenset(p for c in drawn_conductors(model) for p in conductor_ends(model, c))


def stands_among(model: Model, ports: Collection[Id[Terminal]]) -> dict[Id[Terminal], PowerKind]:
    """`drawn_stands` of the ports one symbol draws: a joined port whose wire lands on another pin of the same symbol stands none."""
    power, wired = drawn_stands(model), _wired_ports(model)
    return {
        p: power[p]
        for p in ports
        if p in power and (p in wired or earth_listed(model, p) or not any(q in ports and q in wired for q in same_pin(model, p)))
    }


@digest_cached(DIGEST_CACHE_SIZE)
def hidden_pins(model: Model) -> frozenset[Id[Terminal]]:
    """The pins the sheets do not show: the stand ports `drawn_stands` leaves off, and with `[export] hide_pe` every PE pin (`is_pe_pin`)."""
    left_off = stands(model).keys() - drawn_stands(model).keys()
    return frozenset(left_off | {p for p in terminals(model) if is_pe_pin(model, p)} if export_form_of(model).hide_pe else left_off)


def hangs_on(model: Model, ports: Sequence[Id[Terminal]]) -> Id[Function] | None:
    """The function a box of `ports` hangs on: all its wired far ends are on it and it has strictly more ports.

    The box's own count is that of its ports' functions, hidden pins included; equal counts never hang (BOX-BY-ITS-PINS).
    A conductor that power symbols carry gives no far end, and a mate end is no wire.
    """
    symbols = stands(model).keys() - {p for group in power_ends_split(model) for p in group}
    hosts = {port_function(model, far) for near, far in less_mate_ends(model, far_pins(model, ports)) if not {near, far} <= symbols}
    host = next(iter(hosts)) if len(hosts) == 1 else None
    if host is None:
        return None
    own = {p for f in {port_function(model, p) for p in ports} if f is not None for p in function_ports(model, f)}
    return host if len(function_ports(model, host)) > len(own) else None
