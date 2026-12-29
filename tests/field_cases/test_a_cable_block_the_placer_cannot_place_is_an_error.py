"""Field case (KI-1521, CABLE-UNPLACED): a strip, a motor and a cable in a document; the placer finds no room plan for the block.
The bug (row GAP-FLIP-1521): the block is dropped with no finding, so its page is missing; the build must give a CABLE_UNPLACED ERROR.
Fixed by CABLE-UNPLACED (designer R2853, R3965): lay_out_cables returns (CableLayout, findings)."""

lazy from pathlib import Path

import fransys as fr
from _model_build_cover import CABINET_PAGES
lazy import pytest

from electrical_symbols import LIBRARY
from fransys_layout.engines.cable import engine
from fransys_layout.engines.cable.read import read_blocks


def test_an_unplaceable_cable_block_gives_an_error_naming_the_cable(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Probe: `lay_out_cables` drops the block with no finding, this test fails."""
    d = fr.design("demo_parts")
    er = d.location("ER", "Engine room")
    x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 2, location=er)
    m1 = d.device("M1", "DEMO-MOTOR-4KW", location=er)
    d.cable("W1", "DEMO-CBL-4G1.5", length_m=5).core(1, x1[1], m1.motor.U)
    cover = tmp_path / "cover.md"
    cover.write_text("# Engine room\n", encoding="utf-8")
    monkeypatch.setattr(engine, "place_block", lambda _facts: None)
    result = fr.build(d, fr.document("er", er, pages=CABINET_PAGES, cover=cover))
    found = [f for f in fr.check(result) if f.code == "CABLE_UNPLACED"]
    assert len(found) == 1
    assert found[0].severity.name == "ERROR"
    blocks = read_blocks(result.model, LIBRARY)
    assert [set(found[0].subjects)] == [{i for i in (b.scope, b.subject) if i is not None} for b in blocks]
