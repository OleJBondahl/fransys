"""The wire-row pass: a hinted wire gets its `WireFacet` from what its nets carry (model-0260, WM1).

A `WireRowHint` is a wire the author could not give a row. Its row is, in order: the `source_row` a
port of its physical net states; PE when the net is an earth net; for a power path the rail
`port_rails` gives (every contact closed); else the rail `rest_rails` gives; the DC signal row
when a PLC channel of a DC signal sits on the net; the control row of what `port_rails` gives;
else `OTHER`. A rail counts only inside the wire's own unit and the units below it. Two stated
rows or two rails are a `WIRE_ROW_UNRESOLVED` `ERROR`, and so is a power wire with no size (designer R4591).
"""

import dataclasses
from typing import TYPE_CHECKING, Final

from fransys_model.derive.facts.closure import net_of, port_rails, rest_rails
from fransys_model.derive.facts.house_settings import wire_size
from fransys_model.derive.facts.item_of_port import item_of_port
from fransys_model.derive.facts.net_facts import declared_nets_of, is_earth_net
from fransys_model.derive.facts.roles import function_channels
from fransys_model.derive.facts.unit_index import item_unit
from fransys_model.derive.lookups import unit_chain
from fransys_model.elecdef import Signal
from fransys_model.kernel import Finding, Model, evolve, make_id, natural_join
from fransys_model.vocab.codes import finding
from fransys_model.vocab.facets.wire import WireFacet, wire_facet_key
from fransys_model.vocab.facets.wire_row_hint import WireRowHint
from fransys_model.vocab.finding_ref import ref
from fransys_model.vocab.supply_system import supply_rail_row
from fransys_model.vocab.tables import (
    conductors,
    facets_of,
    nodes,
    supply_systems,
    terminals,
)
from fransys_model.vocab.wiring_rows import WiringRow, control_of

if TYPE_CHECKING:
    from collections.abc import Callable

    from fransys_model.kernel import Id
    from fransys_model.vocab.connectivity import Conductor
    from fransys_model.vocab.core import Terminal, Unit

WIRE_ROW_UNRESOLVED: Final[str] = "WIRE_ROW_UNRESOLVED"
_DC_SIGNALS: Final = frozenset(Signal) - {Signal.RELAY}  # a relay output may switch AC


def _on_net(model: Model, conductor: Conductor) -> tuple[Id[Terminal], ...]:
    net = net_of(model, conductor.a)
    return net.ports if net is not None else (conductor.a, conductor.b)


def _sourced(model: Model, net_ports: tuple[Id[Terminal], ...]) -> set[WiringRow]:
    stated = {terminals(model)[p].source_row for p in net_ports}
    return {row for row in stated if row is not None}


def _signal_on(model: Model, net_ports: tuple[Id[Terminal], ...]) -> bool:
    channels, table = function_channels(model), terminals(model)
    return any((facet := channels.get(table[p].function)) is not None and facet.signal in _DC_SIGNALS for p in net_ports)


def _in_scope(model: Model, wire_unit: Id[Unit] | None, supply_unit: Id[Unit] | None) -> bool:
    """Whether a supply declared in `supply_unit` reaches a wire of `wire_unit` (unit limit)."""
    if wire_unit is None:
        return True
    return supply_unit is not None and wire_unit in unit_chain(model, supply_unit)


def _rail_rows(model: Model, conductor: Conductor, carried_by: Callable[[Model, Id[Terminal]], frozenset[str]]) -> set[WiringRow]:
    unit = item_unit(model, item_of_port(model, conductor.a))
    carried = carried_by(model, conductor.a) | carried_by(model, conductor.b)
    rows: set[WiringRow] = set()
    for supply in supply_systems(model).values():
        if _in_scope(model, unit, supply.unit):
            rows.update(row for rail in carried & set(supply.rails) if (row := supply_rail_row(supply, rail)) is not None)
    return rows


def _earth(model: Model, net_ports: tuple[Id[Terminal], ...]) -> bool:
    return any(is_earth_net(model, net) for port in net_ports for net in declared_nets_of(model, port))


def _one(rows: set[WiringRow], what: str) -> tuple[WiringRow | None, str]:
    """The only row of `rows`, or `None` and why there is none."""
    if len(rows) > 1:
        return None, f"{what} {natural_join(rows)}"
    return next(iter(rows)), ""


def _row(model: Model, hint: WireRowHint, conductor: Conductor) -> tuple[WiringRow | None, str]:
    """The row of `conductor` in WM1's order, or `None` and why two rows or rails clash."""
    net_ports = _on_net(model, conductor)
    if stated := _sourced(model, net_ports):
        return _one(stated, "its net's pins state the rows")
    if _earth(model, net_ports):
        return WiringRow.PE, ""
    if rows := _rail_rows(model, conductor, port_rails if hint.power else rest_rails):
        return _one(rows, "its ends carry rails of the rows")
    if _signal_on(model, net_ports):
        return WiringRow.DC_SIGNAL, ""
    if rows := {control_of(row) for row in _rail_rows(model, conductor, port_rails)}:
        return _one(rows, "its ends carry rails of the rows")
    return WiringRow.OTHER, ""


def _net_name(model: Model, conductor: Conductor) -> str:
    here = set(_on_net(model, conductor))
    named = [n.name for n in nodes(model).values() if n.name and here & set(n.ports)]
    return f"net {min(named)!r}" if named else "an unnamed net"


def _unresolved(model: Model, hint: WireRowHint, conductor: Conductor, why: str) -> Finding:
    message = (
        f"the wire from {ref(conductor.a)} to {ref(conductor.b)} on {_net_name(model, conductor)} "
        f"cannot get its row and size: {why}. Give wire= on that series (a size and a colour, or a row table)"
    )
    return finding(WIRE_ROW_UNRESOLVED, (hint.id, conductor.id), message)


def _facet(model: Model, hint: WireRowHint, conductor: Conductor, row: WiringRow) -> WireFacet | str:
    """The facet the hint's table gives `row`, or why it cannot; a wire with no size takes the `[wiring]` control size."""
    spec = hint.rows[row.value]
    cross_section = hint.cross_section_mm2 if hint.cross_section_mm2 is not None else spec.cross_section_mm2
    if cross_section is None and hint.power:
        return f"row {row.value} is on a power path, which has no default size: give its size with wire="
    cross_section = wire_size(model, cross_section)
    key = wire_facet_key(conductor.key)
    return WireFacet(
        id=make_id(WireFacet, key),
        key=key,
        subject=conductor.id,
        colour=spec.colour,
        cross_section_mm2=cross_section,
        length_mm=None,
        label=hint.label,
    )


def _resolved(model: Model, hint: WireRowHint) -> WireFacet | Finding:
    """The facet of one hinted wire, or the finding that says why it has none."""
    conductor = conductors(model)[hint.subject]
    row, why = _row(model, hint, conductor)
    facet = _facet(model, hint, conductor, row) if row is not None else why
    return _unresolved(model, hint, conductor, facet) if isinstance(facet, str) else facet


def resolve_wire_rows(model: Model) -> tuple[Model, tuple[Finding, ...]]:
    """Write the `WireFacet` of every hinted wire from its row; the rest are `ERROR` findings.

    A wire that already has a facet is skipped, so a second run changes nothing and the model
    comes back as the same object when nothing is hinted. A control wire with no size takes
    the `[wiring]` record's `control_size_mm2` (`wiring_form_of`); a power path with no size is refused.
    """
    done = {f.subject for f in facets_of(model, WireFacet).values()}
    hints = [h for h in facets_of(model, WireRowHint).values() if h.subject not in done]
    results = [(hint, _resolved(model, hint)) for hint in hints]
    findings = tuple(r for _, r in results if isinstance(r, Finding))
    made = [(r, hint) for hint, r in results if isinstance(r, WireFacet)]
    if not made:
        return model, findings
    origins = {facet.id: model.origins[hint.id] for facet, hint in made}
    evolved = evolve(model, put=[f for f, _ in made], origin=next(iter(origins.values())))
    return dataclasses.replace(evolved, origins=frozendict({**evolved.origins, **origins})), findings
