"""The wire marking: text only, one level slot, drawn centred on its point."""

from symdef import Orientation, measure

from electrical_symbols import LIBRARY

MARKING = LIBRARY.get("wire-marking")


def test_the_wire_marking_draws_no_ink_and_has_one_level_slot_at_the_origin() -> None:
    """Fails if it gains an element, a port or a slot, or its slot loses its point or turns."""
    assert (MARKING.elements, MARKING.ports) == ((), ())
    assert {slot.id: (slot.position.x, slot.position.y, slot.turn) for slot in MARKING.slots} == {"mark": (0, 0, False)}


def test_a_marking_text_reads_level_and_is_centred_on_the_point() -> None:
    """Fails if the text is not measured at the slot, is off-centre or is turned."""
    ink = measure(MARKING, Orientation.R0, LIBRARY, texts={"mark": "BK 1"}, text_height=1.0).ink
    assert ink.max.x - ink.min.x > ink.max.y - ink.min.y > 0
    assert (ink.min.x + ink.max.x, ink.min.y + ink.max.y) == (0, 0)


def test_a_marking_with_no_text_has_an_empty_ink_box() -> None:
    """Fails if the empty symbol reserves room: its zero box must reserve none."""
    ink = measure(MARKING, Orientation.R0, LIBRARY).ink
    assert (ink.min, ink.max) == (ink.max, ink.min)
    assert (ink.max.x, ink.max.y) == (0, 0)
