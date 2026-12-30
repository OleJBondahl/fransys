"""A SYSTEM document reads its block diagram without a subject unit (pdf-0052 Q3 amended).

`_diagrams` takes the reading from `document_scope(...).top_level`;
the SYSTEM preset has no unit.
"""

from typing import Any

import fransys as fr
from _build import PDF, WRAP
from _model_build_cover import SYSTEM_PAGES
from fransys._layout_need import diagram_sheets_of
from fransys_pdf import check


def _system(tmp_path: Any) -> Any:
    d = fr.design("demo_parts")
    d.project(title="Demo plant", number="P-1", customer="Demo Co", revision=1, author="d")
    d.revision(1, date="2026-10-15", text="First issue", created="XX")
    l0 = d.location("L0", "Workshop")
    with d.group("F", "Field"):
        hub = d.device("M2", "DEMO-MOTOR-4KW", location=l0)
        leaf = d.device("M1", "DEMO-MOTOR-4KW", location=l0)
    d.cable("W1", "DEMO-CBL-4G1.5", location=l0).core(1, hub.motor.U, leaf.motor.U)
    cover = tmp_path / "cover.md"
    cover.write_text("# Cover\n", encoding="utf-8")
    return fr.build(d, fr.document("system", None, pages=SYSTEM_PAGES, cover=cover))


def test_a_system_document_asks_for_its_block_diagram_drawing(tmp_path):
    """No svg given: the SYSTEM reading finds the diagram's line and names the missing drawing.
    Negating the `top_level` read hides the finding."""
    built = _system(tmp_path)
    sheets = diagram_sheets_of(built.diagrams)
    found = [f.message for f in check(built.model, {}, diagrams=sheets, laid=frozendict(), pdf=PDF, wrap=WRAP) if f.code == "DOCUMENT_NO_DRAWINGS"]
    assert any(m.startswith("BLOCK_DIAGRAM: missing drawing for") for m in found), found
