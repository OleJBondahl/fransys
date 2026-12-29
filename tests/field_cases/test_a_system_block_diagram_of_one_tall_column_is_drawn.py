"""Field case: a system block diagram of one tall column is drawn, not refused.
The bug: the column is taller than the A2 sheet, so no frame is placed and check raises DOCUMENT_NO_DRAWINGS with no document written.
A tall column (a chain of devices) continues on the next sheet; each line to a moved box ends in a marker on both sheets (BLOCK-DIAGRAM-CUT)."""

import tempfile
from pathlib import Path

import fransys as fr
from _field_designs import fc_design
from _model_build_cover import SYSTEM_PAGES

from electrical_symbols import LIBRARY
from fransys_layout import lay_out_diagrams

_LEAVES = 20  # cables of the chain


def test_a_system_block_diagram_of_one_tall_column_is_drawn() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        cover = Path(tmp) / "cover.md"
        cover.write_text("# Station\n", encoding="utf-8")
        d = fc_design("Demo plant", customer="Demo Co", author="d", date="2026-01-01", text="first", created="AB")
        devices = [d.device(f"P{k}", "DEMO-CONN-2P") for k in range(_LEAVES + 1)]
        for k in range(1, _LEAVES + 1):
            d.cable(f"W{k}", "DEMO-CBL-4G1.5", length_m=2).core(1, devices[k - 1].x1[2], devices[k].x1[1])
        result = fr.build(d, fr.document("system", None, pages=SYSTEM_PAGES, cover=cover))
    errors = [f.code for f in fr.check(result) if f.severity.name == "ERROR"]
    assert errors == []
    diagrams, found = lay_out_diagrams(result.model, LIBRARY)
    assert found == ()  # no label overlaps a box (BLOCK-DIAGRAM)
    lines = tuple(line for d in diagrams.diagrams for sheet in d.sheets for line in sheet.lines)
    assert len({line.cable for line in lines}) == _LEAVES
    (diagram,) = diagrams.diagrams
    assert len(diagram.sheets) == 2
    assert sum(len(sheet.markers) for sheet in diagram.sheets) == 2 * (len(lines) - _LEAVES)
