"""Per layout-0076 and WHERE-WIRED, a terminal is drawn in each set that wires it.

A strip terminal `T` in group GA at location FIELD, a connector `k` in group GB at location CAB,
wired `k.1` to `T.inner`, and `T` wired elsewhere too (a cable core from a device at a third
"""

from typing import Any

import fransys_parts
from _dd_core import designation_of
from _dd_core_c import markers_of, ref_texts
from _drawn_pages import drawn_pages, markers_in
from _factory import built
from _model_build_cover import cabinet_document, layout_trigger_document
from fransys_author.design import Design

from fransys_model.kernel import Severity

_PROJECT: dict[str, Any] = {
    "title": "Terminal across locations",
    "number": "P-1010",
    "customer": "Example Co",
    "revision": 1,
    "author": "OJB",
}


def _build(*, under_box: bool):
    """The design of the module docstring; FIELD and CAB under location BOX when `under_box`,
    else two top-level locations."""
    parts = fransys_parts.load("demo_parts")
    d = Design(parts)
    d.project(**_PROJECT)
    d.revision(1, date="2026-09-25", text="First issue", created="XX")
    scope = d.scope("in", at=d.location("BOX", "Box")) if under_box else d.scope("in")
    field, cab = scope.location("FIELD", "Field side"), scope.location("CAB", "Interior")
    terminal = scope.strip("X1", at=field).terminal("DEMO-TB-2.5", group=d.group("GA", "Group A"))
    k = scope.item("DEMO-CONN-2P", name="k", at=cab, group=d.group("GB", "Group B"))
    wire = d.wiring(colour="BU", cross_section="0.5")
    wire(k.fn("x1")[1], terminal.inner)
    frame = d.location("FRAME", "Frame")
    dev = d.item("DEMO-CONN-2P", name="dev", at=frame).fn("x1")
    d.cable("DEMO-CBL-4G1.5", designation="W1", length_mm=5000, at=frame).core(1, dev[1], terminal.function.external)
    return built(parts, d.draft(), layout_trigger_document(), cabinet_document(field), cabinet_document(cab), cabinet_document(frame))


def _ends_of_the_wire(model) -> list[Any]:
    """The (page, marker) pairs of the wire between `k` pin 1 and `T.inner`: the marker naming `k` and the one naming `X1:1`, not the cable's."""
    near_k = markers_of(model, designation_of(model, "k"))
    near_terminal = [(p, m) for p, m in markers_of(model, "X1:1") if not any("-W1" in value for value in ref_texts(m))]
    return near_terminal + near_k


def test_a_terminal_wired_across_two_leaf_locations_is_drawn_in_each_set_that_wires_it() -> None:
    """0 ERROR; T stands in its own set and in the sets of `k` and `dev`, each drawing the wire to it.

    Its own set draws no wire: one marker names `k` pin 1, one `dev` pin 1.
    """
    # UNDO: derive/function_scopes.py `_file`: drop `terminal and k[0] in levels`, T stands once and its wires end in markers
    result = _build(under_box=True)
    assert [f.code for f in result.findings if f.severity is Severity.ERROR] == []
    drawings = drawn_pages(result.model).values()
    assert [sum(symbol.key == "terminal" for symbol in d.symbols) for d in drawings] == [1, 1, 1]
    assert sorted(len(d.wires) for d in drawings) == [0, 1, 1]
    (own,) = [d for d in drawings if not d.wires]
    far = sorted(value.rpartition(" ")[2] for marker in markers_in(own) for value in ref_texts(marker))
    assert far == ["+CAB-J2:1", "+FRAME-J1:1"]


def test_the_same_wire_across_top_level_locations_is_a_pair_of_off_stubs() -> None:
    """Control: two top-level locations draw the wire with off stubs, and it builds."""
    # No UNDO: a control that passes on the base.
    result = _build(under_box=False)
    assert [f.code for f in result.findings if f.severity is Severity.ERROR] == []
    assert [f.code for f in result.findings if f.code == "CONNECTION_NOT_DRAWN"] == []  # R1702
    ends = _ends_of_the_wire(result.model)
    assert len(ends) == 2
    assert ends[0][0] != ends[1][0]  # one stub in each set
    assert {marker.key for _, marker in ends} == {"reference-arrow-turned"}  # the stub kind, each naming the far pin
