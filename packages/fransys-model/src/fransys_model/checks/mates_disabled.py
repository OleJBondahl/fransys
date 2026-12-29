"""Validator: a mate inside one unit, a harness inside a unit and a connected cable screen are refused for now (R1216, R4649, R6553, R6580)."""

from typing import TYPE_CHECKING, Any, Final

from fransys_model.derive.facts.cables import connected_screens
from fransys_model.derive.facts.unit_index import item_unit
from fransys_model.derive.facts.units import marked_harnesses
from fransys_model.vocab.codes import finding
from fransys_model.vocab.finding_ref import ref
from fransys_model.vocab.tables import functions, items, mates
lazy from fransys_model.kernel import Finding, findings_sorted

if TYPE_CHECKING:
    from fransys_model.kernel import Id, Model

MATES_DISABLED: Final[str] = "MATES_DISABLED"
SCREEN_DISABLED: Final[str] = "SCREEN_DISABLED"

_LATER: Final[str] = "move it out of the unit, or draw the connection as a cable or wires; boards and harnesses inside a unit return later"
_SCREEN_LATER: Final[str] = "remove the screen core(...) call: the cable still prints as screened; screen connections return later"
_MATE_FIX: Final[str] = "remove it, or mate across two units"


def _refuse(subject: Id[Any], text: str) -> Finding:
    return finding(MATES_DISABLED, (subject,), text)


def _connected_screens(model: Model) -> list[Finding]:
    """One `SCREEN_DISABLED` per connected screen core, on one pin or two."""
    return [
        finding(
            SCREEN_DISABLED,
            (facet,),
            f"core {index} (screen) of {ref(items(model)[cable])} is connected, which is refused: {_SCREEN_LATER}",
        )
        for facet, cable, index in connected_screens(model)
    ]


def _refused_mates(model: Model) -> list[Finding]:
    """One finding per mate inside one unit or on a function with two mates."""
    held = functions(model)
    ends = [end for m in mates(model).values() for end in (m.a, m.b)]
    found = []
    for mate in mates(model).values():
        whys = (
            ("both halves are in one unit", len({item_unit(model, held[end].item) for end in (mate.a, mate.b)}) == 1),
            ("one connector holds two mates", ends.count(mate.a) > 1 or ends.count(mate.b) > 1),
        )
        if why := next((text for text, hit in whys if hit), None):
            found.append(_refuse(mate.id, f"the mate of {ref(mate.a)} and {ref(mate.b)} is refused, {why}: {_MATE_FIX}"))
    return found


def check_mates_disabled(model: Model) -> tuple[Finding, ...]:
    """Check there is no refused mate, no harness inside a unit and no connected screen; `MATES_DISABLED`, `SCREEN_DISABLED` (`ERROR`).

    A mate between two units is admitted; one finding per thing.
    """
    found = _refused_mates(model)
    found += [
        _refuse(harness, f"the harness {ref(harness)} inside a unit is refused for now: {_LATER}")
        for harness in marked_harnesses(model)
        if item_unit(model, harness) is not None
    ]
    return findings_sorted(found + _connected_screens(model))
