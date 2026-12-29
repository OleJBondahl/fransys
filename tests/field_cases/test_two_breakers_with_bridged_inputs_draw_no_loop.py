"""Field case: one 24 V supply feeds two two-pole breakers, the inputs of each bridged by a busbar, and each breaker feeds a lamp.
The bug: beside the trunk from the supply to both breakers one more wire joins the two bridges, a loop no conductor runs."""

from __future__ import annotations

from typing import TYPE_CHECKING

import fransys as fr
from _model_build_cover import CABINET_PAGES
from fransys.colours import BK, RD

if TYPE_CHECKING:
    from pathlib import Path


def test_two_breakers_with_bridged_inputs_draw_no_loop(tmp_path: Path) -> None:
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    g1 = d.device("G1", "DEMO-PSU-24")
    zero = d.terminal_strip("X2", "DEMO-TB-2.5").run("M24", 3, bridged=True)
    fr.series(getattr(g1.output, "-"), zero, wire=(BK, 2.5))
    for number in (1, 2):
        breaker = d.device(f"F{number}", "DEMO-MCB-2P")
        fr.series(getattr(g1.output, "+"), breaker.main[1], wire=(RD, 2.5))
        fr.series(breaker.main[1], breaker.main[3], wire=fr.BUSBAR)
        fr.series(breaker.main[2], d.device(f"P{number}", "DEMO-LAMP-24").lamp, zero, wire=(RD, 0.75))
    cover = tmp_path / "cabinet.md"
    cover.write_text("# Cabinet\n", encoding="utf-8")
    try:
        findings = fr.build(d, fr.document("cab", cab, pages=CABINET_PAGES, cover=cover)).findings
    except fr.BuildFailedError as failed:
        findings = failed.findings

    assert sorted(f.code for f in findings if f.severity is fr.Severity.ERROR) == []
