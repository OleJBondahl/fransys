"""Field case: a starter and five breaker-fed motors daisy-chained from one supply strip, with a supply fed beside them.
The bug: a marker standing at a sibling pin stepped out with no lead, so its connection was not drawn. Fixed by R6752."""

from __future__ import annotations

from typing import TYPE_CHECKING

import fransys as fr
from _model_build_cover import CABINET_PAGES
from fransys.colours import BK, BU

if TYPE_CHECKING:
    from pathlib import Path


def test_a_marker_stepped_out_from_a_sibling_pin_keeps_its_wire(tmp_path: Path) -> None:
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    x0 = d.terminal_strip("X0", "DEMO-TB-2.5-TWIN")
    ac = d.ac_supply("400V", "230", x0[1], x0[2], x0[3], n=x0[4])
    g1 = d.device("G1", "DEMO-PSU-24")
    dc = d.dc_supply("24VDC", g1)
    plus = d.terminal_strip("X10", "DEMO-TB-2.5").run("24V", 2, bridged=True, rail=fr.L_PLUS)
    minus = d.terminal_strip("X11", "DEMO-TB-2.5").run("0V", 2, bridged=True, rail=fr.M)
    fr.series(dc.plus, plus, wire=(BU, 0.75))
    fr.series(minus, dc.minus, wire=(BU, 0.75))
    fr.series(ac.L1, g1.input, ac.N, wire=(BK, 2.5))
    q1 = d.device("Q1", "DEMO-MCB-3P")
    k1 = d.device("K1", "DEMO-CTR-3P-24")
    f1 = d.device("F1", "DEMO-OVERLOAD-3P")
    x1 = d.terminal_strip("X101", "DEMO-TB-2.5", pe="DEMO-TB-PE-2.5")
    m1 = d.device("M1", "DEMO-MOTOR-4KW")
    fr.series(ac, q1.element, k1.main, f1.main, x1, m1.motor, wire=(BK, 2.5))
    fr.earth(m1.motor.PE, x1.run("PE", 1)[1])
    previous = q1
    for number in range(2, 7):
        breaker = d.device(f"Q{number}", "DEMO-MCB-3P")
        motor = d.device(f"M{number}", "DEMO-MOTOR-4KW")
        line = tuple(getattr(previous.element, pin) for pin in ("1", "3", "5"))
        fr.series(line, breaker.element, motor.motor, wire=(BK, 2.5))
        fr.earth(motor.motor.PE)
        previous = breaker
    cover = tmp_path / "cabinet.md"
    cover.write_text("# Cabinet\n", encoding="utf-8")
    built = fr.build(d, fr.document("cab", cab, pages=CABINET_PAGES, cover=cover))

    codes = {f.code for f in built.findings}
    assert not codes & {"CONNECTION_NOT_DRAWN", "REFERENCE_NOT_READABLE"}
    fr.write(built, tmp_path / "out")
