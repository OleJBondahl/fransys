"""The wire marking (WM5): text only, one slot flat and one turned, drawn centred on its point."""

import pytest
from symdef import Orientation, measure

from electrical_symbols import LIBRARY

MARKING = LIBRARY.get("wire-marking")


def test_the_wire_marking_draws_no_ink_and_has_a_flat_slot_and_a_turned_slot_at_the_origin() -> None:
    """Fails if it gains an element or a port, or a slot loses its point or its turn."""
    assert (MARKING.elements, MARKING.ports) == ((), ())
    assert {slot.id: (slot.position.x, slot.position.y, slot.turn) for slot in MARKING.slots} == {"mark": (0, 0, False), "mark_turned": (0, 0, True)}


@pytest.mark.parametrize(("slot", "wider"), [("mark", "x"), ("mark_turned", "y")])
def test_a_marking_text_reads_along_its_slots_direction_and_is_centred_on_the_point(slot: str, wider: str) -> None:
    """Fails if the text is not measured at the slot, is off-centre, or the turned slot does not turn it."""
    ink = measure(MARKING, Orientation.R0, LIBRARY, texts={slot: "BK 1"}, text_height=1.0).ink
    along, across = (ink.max.x - ink.min.x, ink.max.y - ink.min.y) if wider == "x" else (ink.max.y - ink.min.y, ink.max.x - ink.min.x)
    assert along > across > 0
    assert (ink.min.x + ink.max.x, ink.min.y + ink.max.y) == (0, 0)


def test_a_marking_with_no_text_has_an_empty_ink_box() -> None:
    """Fails if the empty symbol reserves room: its zero box must reserve none."""
    ink = measure(MARKING, Orientation.R0, LIBRARY).ink
    assert (ink.min, ink.max) == (ink.max, ink.min)
    assert (ink.max.x, ink.max.y) == (0, 0)
