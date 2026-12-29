"""Field case: a chain between two rails draws its supply end on top, as a guard.
The bug: none; this guards the rule, never failed, and so carries no xfail.
Fixed by layout-0115: the potential rank of the two end pins decides which breaker is drawn on top."""

import fransys as fr
from _drawn_pages import designation_line, drawn_pages
from _field_designs import fc_design
from _model_build_cover import cabinet_document
from fransys.colours import BU


def _rows() -> dict[str, int]:
    """Each breaker's drawn y (its tag text's top): Q2 next to `+`, Q1 next to `-`."""
    d = fc_design("Chain", location="CAB", date="2026-10-02")
    _cabinet = d.location("CAB", "Cabinet")
    with d.group("G", "Group"):
        psu = d.device("T1", "DEMO-PSU-24")
        q1, q2 = (d.device(tag, "DEMO-MCB-C6") for tag in ("Q1", "Q2"))
        h1 = d.device("H1", "DEMO-LAMP-24")
    wire = (BU, 0.5)
    d.ac_supply("MAINS", 230, psu.input.L, n=psu.input.N)
    d.dc_supply("CONTROL", psu)
    fr.series(getattr(psu.output, "+"), q2.element[1], wire=wire)
    fr.series(q2.element[2], h1.lamp[1], wire=wire)
    fr.series(h1.lamp[2], q1.element[2], wire=wire)
    fr.series(q1.element[1], getattr(psu.output, "-"), wire=wire)
    model = fr.build(d, cabinet_document(_cabinet)).model
    return {
        designation_line(text.text).removeprefix("-"): text.box.y
        for drawing in drawn_pages(model).values()
        for text in drawing.texts
        if text.kind == "TAG"
    }


def test_the_breaker_at_the_plus_rail_stays_above_the_one_at_the_minus_rail() -> None:
    rows = _rows()
    assert rows["Q2"] < rows["Q1"]
