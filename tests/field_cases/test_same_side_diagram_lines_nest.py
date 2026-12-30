"""Field case: a hub cabled to four boxes in a column, and in a ring twelve boards with a hub cabled to four of them and a second cable.
The bug: the farther target did not take the outer end and track, so the spans interleaved (one crossing in the column, two in the ring).
Fixed by layout-0201, same-column ends and tracks nest and take the tracks nearest the column."""

import tempfile
from pathlib import Path

import fransys as fr
import pytest
from _factory import folded
from _field_designs import fc_design
from _field_shared import crossings, diagram_lines
from _model_build_cover import SYSTEM_PAGES

type Edges = tuple[tuple[str, str], ...]

_COLUMN: Edges = (("H", "A"), ("H", "B"), ("H", "C"), ("H", "D"), ("A", "B"), ("A", "C"))
_RING: Edges = (
    *((f"B{i:02d}", f"B{(i + 1) % 12:02d}") for i in range(12)),
    *(("H", f"B{i:02d}") for i in (0, 1, 2, 4)),
    ("B00", "B01"),
)


@folded
def _built(edges: Edges) -> fr.BuildResult:
    tags = sorted({t for edge in edges for t in edge})
    with tempfile.TemporaryDirectory() as tmp:
        cover = Path(tmp) / "cover.md"
        cover.write_text("# Nest\n", encoding="utf-8")
        d = fc_design("Demo plant", customer="Demo Co", author="d", date="2026-01-01", text="first", created="AB")
        devices = {tag: d.device(tag, "DEMO-CONN-4P") for tag in tags}
        used = dict.fromkeys(tags, 0)  # each cable core takes its own pin of a box: a pin takes two conductors at most
        for n, (a, b) in enumerate(edges, start=1):
            used[a] += 1
            used[b] += 1
            d.cable(f"W{n}", "DEMO-CBL-4G1.5", length_m=2).core(1, devices[a].x1[used[a]], devices[b].x1[used[b]])
        return fr.build(d, fr.document("system", None, pages=SYSTEM_PAGES, cover=cover))


@pytest.mark.parametrize("edges", [_COLUMN, _RING], ids=["column", "ring"])
def test_same_side_lines_draw_with_no_crossing(edges: Edges) -> None:
    result = _built(edges)
    assert len(diagram_lines(result)) == len(edges)
    assert crossings(result) == 0
    # the ring has one of its own; a cable name adds none (R6912)
    assert sum(f.code == "WIRE_AS_REFERENCE" for f in result.findings) <= (edges == _RING)


def test_no_wire_of_the_column_loops_under_the_row_of_boxes() -> None:
    drawings = _built(_COLUMN).drawings.values()
    tops = [s.outline.y for drawing in drawings for s in drawing.symbols if s.outline is not None and s.outline.h > 8]
    assert max(y for drawing in drawings for wire in drawing.wires for _, y in wire.points) <= max(tops)
