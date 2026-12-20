"""Validator: a mate, a harness line and a connected cable screen are refused for now (R1216, R1799, R4649)."""

from typing import TYPE_CHECKING, Any, Final

from fransys_model.derive.facts.cables import connected_screens
from fransys_model.derive.facts.units import marked_harnesses
from fransys_model.vocab.codes import finding
from fransys_model.vocab.finding_ref import ref
from fransys_model.vocab.tables import items, mates
lazy from fransys_model.kernel import Finding, findings_sorted

if TYPE_CHECKING:
    from fransys_model.kernel import Id, Model

MATES_DISABLED: Final[str] = "MATES_DISABLED"
SCREEN_DISABLED: Final[str] = "SCREEN_DISABLED"

_LATER: Final[str] = "remove it, or draw the connection as a cable or wires; mates, boards and harness lines return later"
_SCREEN_LATER: Final[str] = "remove the screen core(...) call: the cable still prints as shielded; screen connections return later"


def _refuse(subject: Id[Any], what: str) -> Finding:
    return finding(MATES_DISABLED, (subject,), f"{what} is refused for now: {_LATER}")


def _connected_screens(model: Model) -> list[Finding]:
    """One `SCREEN_DISABLED` per open core that lands on a pin where the product's colour is the screen."""
    return [
        finding(
            SCREEN_DISABLED,
            (facet.id,),
            f"core {facet.index} (screen) of {ref(items(model)[facet.subject])} is connected, which is refused: {_SCREEN_LATER}",
        )
        for facet in connected_screens(model)
    ]


def check_mates_disabled(model: Model) -> tuple[Finding, ...]:
    """Check there is no mate, no marked harness and no connected screen; `MATES_DISABLED`, `SCREEN_DISABLED` (`ERROR`).

    One finding per thing.
    """
    found = [_refuse(mate.id, f"the mate of {ref(mate.a)} and {ref(mate.b)}") for mate in mates(model).values()]
    found += [_refuse(harness, f"the harness line {ref(harness)}") for harness in marked_harnesses(model)]
    return findings_sorted(found + _connected_screens(model))
