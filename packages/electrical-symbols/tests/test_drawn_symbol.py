"""`drawn_symbol` builds the symbol a drawn record names from its texts (es-0076)."""

import pytest
from symdef import SymdefError

from electrical_symbols import LIBRARY, drawn_slots, drawn_symbol

_LONG = "A1.CHANNEL-17"


def test_no_texts_is_the_library_symbol() -> None:
    assert drawn_symbol("coil", (), library=LIBRARY) == LIBRARY.get("coil")


def test_a_box_has_a_port_per_row_in_the_rows_order() -> None:
    box = drawn_symbol("generic-box", (("2", "2"), ("1", "1"), (_LONG, _LONG)), library=LIBRARY)
    assert [p.id for p in box.ports] == ["2", "1", _LONG]


def test_a_longer_marking_widens_the_box_pitch() -> None:
    short = drawn_symbol("generic-box", (("1", "1"), ("2", "2"), ("3", "3")), library=LIBRARY)
    long = drawn_symbol("generic-box", (("1", "1"), ("2", "2"), ("A1.CHANNEL-17", "A1.CHANNEL-17")), library=LIBRARY)
    assert max(p.position.x for p in long.ports) > max(p.position.x for p in short.ports)


def test_another_key_with_texts_is_refused() -> None:
    with pytest.raises(SymdefError, match="takes no texts"):
        drawn_symbol("coil", (("x",),), library=LIBRARY)


def test_a_box_marks_each_port_with_its_marking() -> None:
    slots = drawn_slots("generic-box", (("A1.Q", "Q"), ("2", "2")))
    assert slots == {"marking.A1.Q": "Q", "marking.2": "2"}
    box = drawn_symbol("generic-box", (("A1.Q", "Q"), ("2", "2")), library=LIBRARY)
    assert set(slots) <= {s.id for s in box.slots}


def test_no_texts_set_no_strings() -> None:
    assert drawn_slots("break-contact", ()) == {}


def test_a_box_takes_the_sides_it_is_given():
    """es-0085: `sides` put each port on its own side; none keeps the alternating sides."""
    texts = (("a", "a"), ("b", "b"), ("c", "c"))
    sides = {"a": "n", "b": "n", "c": "s"}
    box = drawn_symbol("generic-box", texts, library=LIBRARY, offsets={"a": 0, "b": 16, "c": 0}, sides=sides)
    assert {p.id: p.direction.name for p in box.ports} == {"a": "N", "b": "N", "c": "S"}
    plain = drawn_symbol("generic-box", texts, library=LIBRARY)
    assert {p.id: p.direction.name for p in plain.ports} == {"a": "N", "b": "S", "c": "N"}
