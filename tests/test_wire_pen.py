"""WIRE-PEN: a line of one wire takes the normal pen, a line of two or more the thick pen."""

import re

import fransys as fr
import fransys_render
import pytest
from _drawn_pages import drawn_pages
from _factory import built
from _field_designs import fc_design
from _model_build_cover import _COVER, SYSTEM_PAGES, cabinet_document
from fransys.colours import BK

from electrical_symbols import LIBRARY

pytestmark = pytest.mark.rule("WIRE-PEN")


def test_a_three_pole_feed_and_a_control_wire_share_one_pen():
    d = fc_design("Pen", location="CAB")
    cab = d.location("CAB", "Cabinet")
    x1, x2 = d.terminal_strip("X1", "DEMO-TB-2.5"), d.terminal_strip("X2", "DEMO-TB-2.5")
    run, control = x1.run("L", 3), x2.run("C", 2)
    with d.group("G", "Group"):
        feeds = [(d.device(f"Q{n}", "DEMO-MCB-3P"), d.device(f"M{n}", "DEMO-MOTOR-4KW")) for n in (1, 2)]
        k1 = d.device("K1", "DEMO-CTR-3P-24")
    for q, m in feeds:  # the two feeds off one three-pole supply run as one bundle
        fr.series((run[1], run[2], run[3]), q.element, m.motor, wire=(BK, 1.5))
    fr.series(control[1], k1.coil, control[2], wire=(BK, 0.75))
    pages = drawn_pages(fr.build(d, cabinet_document(cab)).model).values()
    assert {w.style for page in pages for w in page.wires} == {"wire"}


def test_a_cable_line_is_thick_only_when_it_stands_for_several_cores():
    d = fc_design("Pen")
    motors = {n: d.device(f"M{n}", "DEMO-MOTOR-4KW") for n in (1, 2, 3)}
    three, one = d.cable("W1", "DEMO-CBL-4G1.5"), d.cable("W2", "DEMO-CBL-4G1.5")
    for n, pin in enumerate(("U", "V", "W"), start=1):
        three.core(n, getattr(motors[1].motor, pin), getattr(motors[2].motor, pin))
    one.core(1, motors[2].motor.U, motors[3].motor.U)
    result = built(d, fr.document("system", None, pages=SYSTEM_PAGES, cover=_COVER))
    (svg,) = fransys_render.diagram_sheets(result.model, LIBRARY, result.diagrams, ink="#000000").values()
    widths = sorted(re.findall(r'<polyline[^>]*stroke-width="([0-9.]+)"', svg))
    assert widths == ["0.25", "0.5"], widths
