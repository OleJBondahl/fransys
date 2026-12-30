"""Field case: a motor's power path runs through a cable whose fourth core is green-yellow, to the load's PE pin.
The bug: the core landed only with a PE terminal on the strip before the cable, else a no-PE error or GNYE_NOT_PE.
Fixed by author-0044, the far end lands on the load's PE port and the near end on a free PE terminal or an earth; a second PE core may land there."""

from typing import Any
lazy from pathlib import Path

import fransys as fr
import pytest
from _model_build_cover import CABINET_PAGES
from fransys.colours import BK, GNYE

from fransys_model.derive import core_list_rows


def _build(*, strip: str | None = "pe"):
    """The motor starter's power path; `strip` is `"pe"`, `"plain"` or `None` (no strip)."""
    d = fr.design("demo_parts", location="C1")
    x0 = d.terminal_strip("X2", "DEMO-TB-2.5")
    ac = d.ac_supply("400V", "230", x0[1], x0[2], x0[3], n=x0[4])
    q0, q1 = d.device("Q2", "DEMO-MCB-3P"), d.device("Q1", "DEMO-CTR-3P-24")
    f1 = d.device("F1", "DEMO-OVERLOAD-3P")
    w1 = d.cable("W1", "DEMO-CBL-4G1.5")
    m1 = d.device("M1", "DEMO-MOTOR-4KW")
    path: list[object] = [ac, q0.element, q1.main, f1.main]
    if strip is not None:
        pe: dict[str, Any] = {"pe": "DEMO-TB-PE-2.5"} if strip == "pe" else {}
        path.append(d.terminal_strip("X1", "DEMO-TB-2.5", **pe))
    fr.series(*path, w1, m1, wire=(BK, 2.5))
    return d, w1, m1, x0


def test_a_later_core_call_for_the_pe_core_names_the_series() -> None:
    _, w1, m1, x0 = _build()
    with pytest.raises(fr.AuthorError, match=r"fr\.series\(400V, Q2, Q1, F1, X1, W1, M1\)"):
        w1.core(GNYE, m1.motor.PE, x0[1])


def test_a_second_pe_core_onto_the_motors_pe_pin_builds_and_draws(tmp_path: Path) -> None:
    d, _, m1, _ = _build()
    d.location("C1", "Cabinet")
    d.cable("W2", "DEMO-CBL-4G1.5").core(GNYE, m1.motor.PE, d.terminal_strip("X3", "DEMO-TB-PE-2.5")[1])
    (cover := tmp_path / "cover.md").write_text("# Cabinet\n", encoding="utf-8")
    result = fr.build(d, fr.document("C1", d.location("C1", "Cabinet"), pages=CABINET_PAGES, cover=cover))
    ends = [(f"{r.end_a}:{r.pin_a}", f"{r.end_b}:{r.pin_b}") for r in core_list_rows(result.model)]
    assert sum("+C1-M1:PE" in row for row in ends) == 2
    assert any(s.kind == "junction" for page in result.drawings.values() for s in page.symbols)
    assert [f.code for f in result.findings if f.severity is fr.Severity.ERROR] == []
