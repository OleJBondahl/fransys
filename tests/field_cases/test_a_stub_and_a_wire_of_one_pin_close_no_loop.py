"""Field case: one pin has a reference stub and a wire, on a chain of three wires over a page break.
The bug: the wire ran on through the stub's marker port cell and drew a loop. Fixed by R6590: the router enters that cell only where it ends."""

from __future__ import annotations

from typing import TYPE_CHECKING

import fransys as fr
from _model_build_cover import CABINET_PAGES

if TYPE_CHECKING:
    from pathlib import Path


def test_a_stub_and_a_wire_of_one_pin_close_no_loop(tmp_path: Path) -> None:
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    with d.group("A", "Supply"):
        a1 = d.device("A1", None, terminals=("P", "M"), external=True)
    with d.group("K", "Relay"):
        k2 = d.device("K2", "DEMO-RLY-2CO-24")
    with d.group("B", "Far box") as second:
        a4 = d.device("A4", None, terminals=("P", "M"), external=True)
    with d.group("C", "Next box"):
        a5 = d.device("A5", None, terminals=("P", "M"), external=True)
    with d.group("W", "Wiring"):
        fr.series(a4.P, k2.coil.A1)
        fr.series(k2.coil.A1, a1.P)
        fr.series(a1.P, a5.P)
        fr.series(k2.coil.A2, a1.M)
    fr.layout.sheet(second)
    cover = tmp_path / "cabinet.md"
    cover.write_text("# Cabinet\n", encoding="utf-8")
    built = fr.build(d, fr.document("cab", cab, pages=CABINET_PAGES, cover=cover))

    assert "CONNECTION_DRAWN_TWICE" not in {f.code for f in built.findings}
    fr.write(built, tmp_path / "out")
