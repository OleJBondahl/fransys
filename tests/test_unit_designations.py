"""Short designations (owner ruling, generalising I4 R2): on a page of a unit's own drawing (known: DANGLING_WIRE_END KI-414)
set a component's tag prints its item designation only, below the unit's sole root ("-K1",
"-X2"); the page already states the location, unit and groups. The top-level set prints the
"""

import re
from pathlib import Path
from typing import Any

import pytest
from _drawn_pages import designation_line, drawn_pages
from _model_build_cover import printed
from fransys_author.design import Design
from gate_scan import load_module

from fransys_model.derive import page_document, set_context, unit_release
from fransys_model.derive.drawing_text import marker_text
from fransys_model.layout import DrawingSet, LinkMarker, Page, layout_of
from fransys_model.vocab.tables import units

# the worked example's own builder, loaded by path (root tests are not a package)
_EXAMPLE = load_module("units_worked_example", Path(__file__).with_name("test_units_worked_example.py"))
_build_system = _EXAMPLE._build_system


def _tag_texts_by_set():
    model = _build_system()[0].model
    pages, sets = layout_of(model, Page), layout_of(model, DrawingSet)
    found: dict[Any, Any] = {}
    for page, drawing in drawn_pages(model).items():
        unit = set_context(sets[pages[page].drawing_set])
        name = unit_release(model, unit).name if unit else None
        found.setdefault(name, set()).update(designation_line(t.text) for t in drawing.texts if t.kind == "TAG")
    return found


def _stubs_of(name: str) -> list[str]:
    """The link marker texts on the pages of the unit released as `name`."""
    model = _build_system()[0].model
    pages, sets = layout_of(model, Page), layout_of(model, DrawingSet)
    found = []
    for marker in layout_of(model, LinkMarker).values():
        unit = sets[pages[marker.page].drawing_set].unit
        if unit and unit_release(model, unit).name == name:
            found.append(marker_text(model, page_document(model, layout_of(model, Page)[marker.page]), marker))
    return found


@pytest.mark.rule("DESIGNATION-SCHEME")
def test_the_board_units_own_set_prints_item_designations_below_its_root() -> None:
    """The board `A1` is the unit's sole root and the page states its aspects: "-K1", not
    "=BRD-K1" or "=BRD+ER+C1-A1-K1". The 2-pin connector `X1` prints `-X1` in its box tag (at a
    harness line's end, layout-0155). The strip `-X2` above it is not drawn here (R7118): each
    stub names its far pin and where it is drawn, and the cable's name `-W1` is still printed."""
    tags = _tag_texts_by_set()["demo-io-board"]
    assert "-K1" in tags
    assert {t for t in tags if t != "-K1"} == {"-X1"}
    stubs = _stubs_of("demo-io-board")
    assert stubs
    assert all(re.fullmatch(r"-W1 [\u2190\u2192] \+ER\+C[12]-X2:[12] p\d+:\d[A-Z]", t) for t in stubs), stubs


@pytest.mark.rule("DESIGNATION-SCHEME")
def test_a_cabinets_own_set_and_the_top_level_print_no_aspect() -> None:
    """No set prints an aspect (layout-0066), but the place of a name shared by both cabinets on the pages of no unit (R7444)."""
    texts = _tag_texts_by_set()
    assert {"-X2:1", "-X2:2"} <= texts["demo-pump-cabinet"]
    assert "-M1" in texts[None]
    assert all((name is None and re.fullmatch(r"\+ER\+C[12]-X2:[12]", t)) or not {"+", "="} & set(t) for name, tags in texts.items() for t in tags)


def test_a_units_own_bom_and_terminal_rows_leave_out_its_root() -> None:
    """L4: every export of a unit's own document follows R2, so the board unit's BOM names
    its relay "K1", as its drawing does, not "A1-K1"; the whole model's BOM keeps "A1-K1".
    Can-fail: drop `unit=` from `bom_lines`' designations and the first assertion fails."""
    from fransys_model.derive import bom_lines

    model = _build_system()[0].model
    board = next(u.id for u in units(model).values() if unit_release(model, u.id).name == "demo-io-board")
    own = {d for line in bom_lines(model, scope=board) for d in line.designations}
    everything = {d for line in bom_lines(model) for d in line.designations}
    assert "-K1" in own
    assert not any(d.startswith("-U1-") for d in own)
    assert "-U1-K1" in everything


def test_a_top_level_cable_in_a_units_location_leaves_that_location_own() -> None:
    """W3 (refinement of R2): a cable crosses locations by nature, so a top-level
    cable placed at the cabinet's `+C1` (wired to the cabinet's boundary connector)
    never un-owns `+C1`: the cabinet's own set still prints "+C1".
    Can-fail, checked by hand: count cable items in `own_nodes` again and "C1"
    leaves the cabinet's own nodes."""
    import fransys as fr
    import fransys_parts

    from fransys_model.derive.unit_nodes import own_nodes
    from fransys_model.vocab.tables import aspect_nodes

    parts = fransys_parts.load("demo_parts")
    d = Design(parts)
    d.project(**_EXAMPLE._PROJECT)
    d.revision(1, date="2026-09-22", text="First issue", created="XX")
    u = d.scope("cab").unit("demo-pump-cabinet", revision=1, interface="1")
    u.revision(1, date="2026-01-01", text="First release", created="XX")
    c1 = u.location("C1", "Pump cabinet")
    x1 = u.item("DEMO-CONN-2P", designation="X1", at=c1, group=u.group("FLD", "Field wiring"))
    u.boundary(x1)
    fld, field = d.location("FLD", "Field"), d.group("FLD", "Field wiring")
    p2 = d.item("DEMO-CONN-2P", designation="P2", at=fld, group=field)
    cable = d.cable("DEMO-CBL-4G1.5", name="w3c", at=c1)
    cable.core(1, x1[1], p2[1])
    cable.core(2, x1[2], p2[2])
    model = fr.build(parts, *printed(d.draft())).model
    (cabinet,) = units(model)
    assert "C1" in {aspect_nodes(model)[node].label.text for node in own_nodes(model, cabinet)}
