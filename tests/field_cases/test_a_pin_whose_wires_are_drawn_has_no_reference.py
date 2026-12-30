"""Field case: a part joins two of its pins inside and each pin's wire is drawn whole.
The bug: each pin got a reference that named that same wire and lay on it (R7414)."""

lazy from pathlib import Path

import fransys as fr

from fransys_model.layout import LinkMarker, layout_of


def test_a_linked_pin_whose_wires_are_drawn_has_no_reference(tmp_path: Path) -> None:
    d = fr.design("demo_parts", location="C1")
    x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 4)
    b2 = d.device("B2", "DEMO-TX-3W-2V")
    for row, port in enumerate((b2.power[1], b2.power[3], b2.power[4], b2.feed[2]), 1):
        fr.series(x1[row].inner, port, wire=("BK", 0.75))
    (cover := tmp_path / "cover.md").write_text("# Cabinet\n", encoding="utf-8")
    pages = (fr.PageKind.COVER, fr.PageKind.SCHEMATIC)
    built = fr.build(d, fr.document("cabinet", d.location("C1", "Cabinet"), pages=pages, cover=cover))
    assert "WIRE_OVER_REFERENCE" not in {f.code for f in built.findings}
    assert not layout_of(built.model, LinkMarker)
