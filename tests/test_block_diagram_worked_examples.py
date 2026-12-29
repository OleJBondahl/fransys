"""The block-diagram spec's two worked examples, as tests on invented models.

"Worked example 1" and "Worked example 2" of the block-diagram spec. Example 1 is a
station-shaped system built from the demo parts: one tagged cabinet with no
"""
# CONNECTION_NOT_DRAWN 6 per default-salt build set (MATES-DISABLED): mated, harness or board-unit input, refused for now (R1216).

import fransys as fr
import fransys_parts
from _model_build_cover import _COVER, CABINET_PAGES, printed, subject_name
from fransys_author.design import Design
from test_units_worked_example import _PROJECT, _build_cabinet_own, _build_system

from fransys_model.derive import block_diagram
from fransys_model.derive.block_diagram import (
    box_dashed,
    box_lines,
    diagram_facts,
    diagram_lines,
)
from fransys_model.derive.drawing_text import outline_title
from fransys_model.vocab.tables import units as units_table


def _station(*, second_strip=False):
    """Cabinet `-U1` (strips X1, X3, connector C1); four cables to a strip, two motors, a switch."""
    parts = fransys_parts.load("demo_parts")
    d = Design(parts)
    d.project(**_PROJECT)
    d.revision(1, date="2026-09-22", text="First issue", created="XX")
    u = d.scope("cab").unit("demo-pump-cabinet", revision=2, interface="1", tag="U1")
    u.revision(2, date="2026-01-01", text="First release", created="XX")
    grp = u.group("FLD", "Field wiring")
    x1, x3 = u.strip("X1"), u.strip("X3")
    t1 = x1.terminal("DEMO-TB-2.5", group=grp)
    t11, t21 = (x3.terminal("DEMO-TB-2.5", group=grp) for _ in range(2))
    c1 = u.item("DEMO-CONN-2P", designation="C1", group=grp)
    for handle in (t1, t11, t21, c1):
        u.boundary(handle)
    field = d.group("EXT", "Field")
    ext = d.location("EXT", "External")
    x0 = d.strip("X2", external=True, at=ext)
    t0 = x0.terminal("DEMO-TB-2.5", group=field)
    m1 = d.item("DEMO-MOTOR-4KW", designation="M1", group=field, at=ext)
    m2 = d.item("DEMO-MOTOR-4KW", designation="M2", group=field, at=ext)
    k1 = d.item("DEMO-SWITCH-2P", designation="K1", group=field, external=True, at=ext)
    d.cable("DEMO-CBL-4G1.5", designation="W1").core(1, t1.outer, t0.outer)
    w11 = d.cable("DEMO-CBL-4G1.5", designation="W11")
    w11.core(1, t11.outer, m1.U)
    if second_strip:
        t12 = x1.terminal("DEMO-TB-2.5", group=grp)
        u.boundary(t12)
        w11.core(2, t12.outer, m1.V)
    d.cable("DEMO-CBL-4G1.5", designation="W21").core(1, t21.outer, m2.U)
    w3 = d.cable("DEMO-CBL-4G1.5", designation="W3")
    w3.core(1, k1.fn("x1")[1], c1[1])
    subjects = ("demo-pump-cabinet", ext) if second_strip else ()
    documents = [fr.document(subject_name(subject), subject, pages=CABINET_PAGES, cover=_COVER) for subject in subjects]
    return fr.build(parts, *printed(d.draft()), *documents).model


def test_the_system_reading_draws_five_boxes_and_four_lines_with_their_tabs():
    """Worked example 1: cabinet `-U1` over its title, and the tabs `-X1`, `-X3` twice, `-C1`."""
    model = _station()
    lines = diagram_lines(model, None)
    assert [line.designation for line in lines] == ["-W1", "-W3", "-W11", "-W21"]
    boxes = {box for line in lines for box in (line.a, line.b)}
    assert len(boxes) == 5
    tabs = sorted(tab for line in lines for tab in (line.tab_a, line.tab_b) if tab)
    assert tabs == ["-C1", "-X1", "-X3", "-X3"]
    (cabinet,) = (box for box in boxes if box.kind == "unit")
    assert box_lines(model, cabinet, None) == ("-U1", outline_title(model, cabinet))
    dashed = sorted(box_lines(model, box, None)[0] for box in boxes if box_dashed(model, box))
    assert len(dashed) == 2
    assert not any("by others" in text for text in dashed)
    assert diagram_facts(model, None) == ()


def test_a_cabinets_own_reading_draws_its_cable_to_the_board_box_with_a_full_tab():
    """Worked example 2: strip `-X2` to the board instance; the board's tab reads `-U1-X1`."""
    model = _build_cabinet_own(prefix="p", name="C1")[0].model
    (cabinet,) = (u for u in units_table(model) if diagram_lines(model, u))
    (line,) = diagram_lines(model, cabinet)
    assert line.designation == "-W1"
    assert {line.tab_a, line.tab_b} == {None, "-U1-X1"}
    texts = sorted(box_lines(model, box, cabinet) for box in (line.a, line.b))
    assert texts == [("-X2",), (outline_title(model, line.b if line.b.kind == "unit" else line.a),)]
    assert diagram_lines(model, None) == ()
    assert [u for u in units_table(model) if u != cabinet and diagram_lines(model, u)] == []


def test_a_core_landing_on_a_second_strip_drops_the_cabinet_tab_of_that_line():
    """`-W11` lands on two strips, so its cabinet end has no tab."""
    model = _station(second_strip=True)
    tabs = sorted((line.designation, tab) for line in diagram_lines(model, None) for tab in (line.tab_a, line.tab_b) if tab)
    assert tabs == [("-W1", "-X1"), ("-W21", "-X3"), ("-W3", "-C1")]


def test_a_located_unit_instance_prints_its_place_on_line_one():
    """The units fixture's system reading: cabinets with a place and no tag print `+ER+C1`."""
    model = _build_system()[0].model
    lines = diagram_lines(model, None)
    firsts = {box_lines(model, box, None)[0] for line in lines for box in (line.a, line.b) if box.kind == "unit"}
    assert firsts == {"+ER+C1", "+ER+C2"}


def _pairs(model):
    """The sorted pair of box texts each block-diagram line joins, one tuple per line."""
    return sorted(tuple(sorted(box_lines(model, box, None)[0] for box in (line.a, line.b))) for line in diagram_lines(model, None))


def test_a_chain_cable_draws_only_the_pairs_its_cores_join():
    """KI-1461: cores X4-X5 and X5-X6 draw two lines and no line from X4 to X6."""
    d = fr.design("demo_parts")
    j = {tag: d.device(tag, "DEMO-CONN-4P") for tag in ("X4", "X5", "X6")}
    cable = d.cable("W1", "DEMO-CBL-4G1.5")
    cable.core(1, j["X4"].x1[1], j["X5"].x1[1])
    cable.core(2, j["X5"].x1[2], j["X6"].x1[2])
    assert _pairs(fr.build(d).model) == [("-X4", "-X5"), ("-X5", "-X6")]


def test_a_star_cable_draws_one_line_per_core_from_the_hub():
    """KI-1461: a star from X4 draws three lines, each joining X4 to one other box."""
    d = fr.design("demo_parts")
    j = {tag: d.device(tag, "DEMO-CONN-4P") for tag in ("X4", "X5", "X6", "X7")}
    cable = d.cable("W1", "DEMO-CBL-4G1.5")
    cable.core(1, j["X4"].x1[1], j["X5"].x1[1])
    cable.core(2, j["X4"].x1[2], j["X6"].x1[1])
    cable.core(3, j["X4"].x1[3], j["X7"].x1[1])
    pairs = _pairs(fr.build(d).model)
    assert len(pairs) == 3
    assert all("-X4" in pair for pair in pairs)


def test_a_two_box_cable_draws_exactly_one_line():
    """KI-1461: two cores that join the same two boxes draw one line."""
    d = fr.design("demo_parts")
    j = {tag: d.device(tag, "DEMO-CONN-4P") for tag in ("X4", "X5")}
    cable = d.cable("W1", "DEMO-CBL-4G1.5")
    cable.core(1, j["X4"].x1[1], j["X5"].x1[1])
    cable.core(2, j["X4"].x1[2], j["X5"].x1[2])
    assert len(_pairs(fr.build(d).model)) == 1


def test_a_cable_whose_cores_reach_two_boxes_but_join_none_files_the_one_box_finding(monkeypatch):
    """R3786: cores X4-X6 and X5-X6 with X6 outside the reading reach X4 and X5, join no pair, draw no line and file DIAGRAM_CABLE_ONE_BOX."""
    d = fr.design("demo_parts")
    j = {tag: d.device(tag, "DEMO-CONN-4P") for tag in ("X4", "X5", "X6")}
    cable = d.cable("W1", "DEMO-CBL-4G1.5")
    cable.core(1, j["X4"].x1[1], j["X6"].x1[1])
    cable.core(2, j["X5"].x1[1], j["X6"].x1[2])
    model = fr.build(d).model
    real = block_diagram.end_box
    monkeypatch.setattr(
        block_diagram, "end_box", lambda m, port, unit: e if (e := real(m, port, unit)) and box_lines(m, e.box, unit)[0] != "-X6" else None
    )
    assert diagram_lines(model, None) == ()
    assert [fact.code for fact in block_diagram.diagram_facts(model, None)] == ["DIAGRAM_CABLE_ONE_BOX"]
