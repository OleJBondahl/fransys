"""R7444: on one page two different items never print one name."""

import fransys_parts
import pytest
from _drawn_pages import drawn_pages
from _factory import built as built_once
from _model_build_cover import printed
from fransys_el import placement_syms
from test_external_items_worked_example import _build
from test_units_worked_example import _system_design

from fransys_model.derive import tag_text
from fransys_model.derive.document_sets import set_context
from fransys_model.derive.facts.item_of_port import item_of_port
from fransys_model.derive.order_placements import function_placements
from fransys_model.derive.stub_text import _cable_and_head
from fransys_model.layout import ConnectorView, DrawingSet, LinkMarker, Page, layout_of
from fransys_model.vocab.tables import functions


def _units():
    parts = fransys_parts.load("demo_parts")
    design, _, _ = _system_design(parts, linked=True, spares=True)
    return built_once(parts, *printed(design.draft())).model


@pytest.mark.parametrize("build", [_build, lambda: _build(x0_external=False, switch_external=False), _units])
def test_no_page_prints_one_name_for_two_items(build):
    model, names = build(), {}
    pages, sets = layout_of(model, Page), layout_of(model, DrawingSet)
    unit_of = {page: set_context(sets[row.drawing_set]) for page, row in pages.items()}
    for function, rows in function_placements(model).items():
        for page, _ in rows:
            names.setdefault((page, tag_text(model, function, unit=unit_of[page])), set()).add(functions(model)[function].item)
    for marker in layout_of(model, LinkMarker).values():
        for pair in marker.pairs:
            cable, head, tail = _cable_and_head(model, unit_of[marker.page], pair.carrier, pair.far, pair.port)
            names.setdefault((marker.page, head + tail), set()).add(item_of_port(model, pair.far))
            if cable:
                names.setdefault((marker.page, cable), set()).add(pair.carrier)
    assert {"+ER+C1-X2:2", "+ER+C2-X2:2"} <= {name for _, name in names}
    assert [name for (_, name), held in names.items() if len(held) > 1] == []


def test_a_pin_tag_and_a_where_line_state_the_place():
    parts = fransys_parts.load("demo_parts")
    d = _system_design(parts)[0]
    out = getattr(d.item("DEMO-PSU-24", designation="G1", at=d.location("FLD", "Field")).fn("output"), "+")
    d.node("24V", out, cls="power", potential="24V")
    d.supply("24VDC", current="dc", rails={"24V": ("24", None)}, pins=[out])
    for name in ("C3", "C4"):
        u = d.scope(name).unit("demo-fed", revision=1, interface="1")
        u.revision(1, date="2026-01-01", text="First", created="XX")
        c = u.location(name, "Cabinet")
        x1 = u.item("DEMO-CONN-4P", designation="X1", at=c)
        lamp = u.item("DEMO-LAMP-24", designation="H1", at=c).fn("lamp")
        u.cable("DEMO-CBL-4G1.5", designation="W1", at=c).core(1, x1[1], lamp[1])
        u.boundary(x1)
        u.connector_view(ConnectorView.PINS, [x1.fn("x1").id])
        d.wiring(colour="BU", cross_section="0.5")(out, x1[1])
    pages = drawn_pages(built_once(parts, *printed(d.draft()), fresh=True).model).values()
    texts = {t.text.split()[0] for page in pages for t in page.texts if t.kind in ("TAG", "WHERE")}
    assert {"+C3-X1:1", "+C4-X1:1", "+C3-W1", "+C4-W1"} <= texts


def test_a_cable_annex_on_a_page_of_no_unit_states_the_place_and_keeps_its_room(monkeypatch):
    measured, size = [], placement_syms.label_sizes
    monkeypatch.setattr(placement_syms, "label_sizes", lambda library, text, height: measured.append(text) or size(library, text, height))
    parts = fransys_parts.load("demo_parts")
    d = _system_design(parts)[0]
    field = d.location("FLD", "Field")
    for name in ("C3", "C4"):
        x1 = d.item("DEMO-CONN-4P", designation=f"X{name}", at=field)
        lamp = d.item("DEMO-LAMP-24", designation=f"H{name}", at=field).fn("lamp")
        u = d.scope(name).unit("demo-fed", revision=1, interface="1")
        u.revision(1, date="2026-01-01", text="First", created="XX")
        u.cable("DEMO-CBL-4G1.5", designation="W1", at=u.location(name, "Cabinet")).core(1, x1[1], lamp[1])
    pages = drawn_pages(built_once(parts, *printed(d.draft()), fresh=True).model).values()
    assert {"+C3-W1", "+C4-W1"} <= {t.text for page in pages for t in page.texts if t.kind == "TAG"} & set(measured)
