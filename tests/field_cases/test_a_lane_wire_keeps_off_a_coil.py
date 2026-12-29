"""Field case: the NO wire of a changeover contact ran along the edge of a coil standing under its NC throw (WIRE-ALONG-COIL)."""

lazy from pathlib import Path

import fransys as fr
from _model_build_cover import CABINET_PAGES


def test_the_wire_of_one_throw_does_not_run_along_the_coil_under_the_other(tmp_path: Path) -> None:
    d = fr.design("demo_parts", location="CAB")
    d.project(title="Lane wire", number="P-1", customer="Example Co", revision=1, author="XX")
    d.revision(1, date="2026-12-22", text="First issue", created="XX")
    cab = d.location("CAB", "Cabinet")
    x1 = d.terminal_strip("X1", "DEMO-TB-2.5")
    plus, minus = x1.run("24V", bridged=True), x1.run("GND", bridged=True)
    between = d.terminal_strip("X2", "DEMO-TB-2.5").run("T", 2)
    first, second = d.device("K1", "DEMO-RLY-2CO-24"), d.device("K2", "DEMO-RLY-2CO-24")
    coil = d.device("K3", "DEMO-CTR-3P-24").coil
    fr.series(plus, first.co_1[11])
    fr.series(first.co_1[12], between[1], coil.A1)
    fr.series(coil.A2, second.co_1[12])
    fr.series(first.co_1[14], between[2], second.co_1[14])
    fr.series(second.co_1[11], minus)
    (tmp_path / "cover.md").write_text("# Cabinet\n", encoding="utf-8")
    result = fr.build(d, fr.document("cab", cab, pages=CABINET_PAGES, cover=tmp_path / "cover.md"))
    assert [f.message for f in fr.check(result) if f.code == "OVERLAP" or f.severity is fr.Severity.ERROR] == []
