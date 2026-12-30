"""Field case: seven connector devices joined by six cables, two of them supplied by others (external=True), read at system level.
The bug: a unit's block diagram drew no dashed box for its two external devices (external-items spec Y3 left its set unmarked).
An external device now stands on the system block diagram as a solid box, like our own (R6318 B1)."""

from test_a_cable_tree_draws_on_the_block_diagram_without_crossings import _TAGS, _built

from electrical_symbols import LIBRARY
from fransys_layout import lay_out_diagrams

_EXTERNAL = ("P3", "P6")


def test_the_system_reading_draws_each_external_device_solid() -> None:
    diagrams, _ = lay_out_diagrams(_built(external=_EXTERNAL).model, LIBRARY)
    boxes = tuple(box for d in diagrams.diagrams for sheet in d.sheets for box in sheet.boxes)
    assert len(boxes) == len(_TAGS)
    assert not any(box.dashed for box in boxes)


def test_the_names_of_the_cables_leave_every_wire_a_path() -> None:
    assert "WIRE_AS_REFERENCE" not in {f.code for f in _built(external=_EXTERNAL).findings}
