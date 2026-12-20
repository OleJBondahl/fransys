"""The one reader of `Boundary` as a unit's interface: its pins."""

from fransys_model.derive.designation import port_marking
from fransys_model.derive.facts.units import boundary
from fransys_model.derive.indexes import build_indexes
from fransys_model.derive.order_ladder import pin_rungs
from fransys_model.vocab.tables import HasTables, terminals
lazy from fransys_model.kernel import Id
lazy from fransys_model.vocab.core import Terminal, Unit


def unit_boundary_pins(model: HasTables, unit: Id[Unit] | None) -> tuple[Id[Terminal], ...]:
    """The ports of `unit`'s boundary functions: boundary functions as `boundary` orders them, pins in pin order."""
    if unit is None:
        return ()
    ports_of = build_indexes(model).ports_by_function
    return tuple(
        port
        for function in boundary(model, unit)
        for port in sorted(ports_of.get(function, ()), key=lambda p: pin_rungs(port_marking(model, p), terminals(model)[p].key))
    )
