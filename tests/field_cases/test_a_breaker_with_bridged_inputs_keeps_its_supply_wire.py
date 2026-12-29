"""Field case: a 24 V supply feeds a two-pole breaker whose inputs are bridged, and each pole feeds the lamps of one strip run.
The bug: over two rows of a page the wire from supply to breaker is lost."""

from __future__ import annotations

from typing import TYPE_CHECKING

import fransys as fr
import pytest
from _model_build_cover import CABINET_PAGES
from fransys.colours import BK, BN, BU, RD

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize(("breaker", "lamps"), [("F2", (1, 2)), ("Q2", (1, 9))], ids=["breaker-before-lamps", "two-rows"])
def test_a_breaker_with_bridged_inputs_keeps_its_supply_wire(breaker: str, lamps: tuple[int, int], tmp_path: Path) -> None:
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    g1 = d.device("G1", "DEMO-PSU-24")
    x1 = d.terminal_strip("X1", "DEMO-TB-2.5")
    f1 = d.device("F1", "DEMO-MCB-2P")
    q2 = d.device(breaker, "DEMO-MCB-2P")
    x2 = d.terminal_strip("X2", "DEMO-TB-2.5")
    first = x2.run("P24", lamps[0] + 1, bridged=True)
    zero = x2.run("M24", sum(lamps) + 1, bridged=True)
    second = x2.run("P24B", lamps[1] + 1, bridged=True)
    for n, pin, colour in ((1, g1.input.L, BN), (2, g1.input.N, BU)):
        fr.series(x1[n], f1.main[2 * n - 1], wire=(colour, 2.5))
        fr.series(f1.main[2 * n], pin, wire=(colour, 2.5))
    fr.series(getattr(g1.output, "+"), q2.main[1], wire=(RD, 2.5))
    fr.series(q2.main[1], q2.main[3], wire=fr.BUSBAR)
    fr.series(q2.main[2], first, wire=(RD, 2.5))
    fr.series(q2.main[4], second, wire=(RD, 2.5))
    fr.series(getattr(g1.output, "-"), zero, wire=(BK, 2.5))
    for number in range(1, sum(lamps) + 1):
        lamp = d.device(f"P{number}", "DEMO-LAMP-24")
        fr.series(first if number <= lamps[0] else second, lamp.lamp, zero, wire=(RD, 0.75))
    cover = tmp_path / "cabinet.md"
    cover.write_text("# Cabinet\n", encoding="utf-8")
    try:
        findings = fr.build(d, fr.document("cab", cab, pages=CABINET_PAGES, cover=cover)).findings
    except fr.BuildFailedError as failed:
        findings = failed.findings

    assert sorted(f.code for f in findings if f.severity is fr.Severity.ERROR) == []
