"""Validator: a connection point, terminal or device pin, takes at most the conductors its part states (R1266, R4279, R4280)."""

from typing import TYPE_CHECKING, Final

from fransys_model.checks._finding import ordered
from fransys_model.derive.facts.terminal_points import conductors_per_point, point_conductors
from fransys_model.vocab.codes import finding
from fransys_model.vocab.finding_ref import ref
from fransys_model.vocab.tables import functions, items, ports
lazy from fransys_model.kernel import Finding

if TYPE_CHECKING:
    from fransys_model.kernel import Model

POINT_OVERFILLED: Final[str] = "POINT_OVERFILLED"


def check_terminal_point_capacity(model: Model) -> tuple[Finding, ...]:
    """Check no point, terminal or device pin, has more wires and cable cores than its part states; `POINT_OVERFILLED` (`ERROR`).

    A bridge counts none. A terminal takes one per point and a device pin two, unless its part states more.
    """
    landed = point_conductors(model)
    return ordered(
        [
            finding(
                POINT_OVERFILLED,
                (port.id,),
                f"point {port.name!r} of {ref(items(model)[function.item])} has {landed[port.id]} conductors "
                f"but its part takes {conductors_per_point(model, function.id)}",
            )
            for port in ports(model).values()
            if landed.get(port.id, 0) > conductors_per_point(model, port.function)
            for function in [functions(model)[port.function]]
        ]
    )
