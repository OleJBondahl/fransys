"""Field case: every reference of one net takes the same fill, on every page.
The bug: none; a reader asked for one net's references to share a colour across the whole PDF.
Fixed by render-0013 (REF-COLOURS C1 and C2): a reference's fill is its net's tint, from the net's lowest `#n` (model-0255)."""

import re
import tempfile
from pathlib import Path

import fransys as fr
import pytest
from _field_designs import fc_design
from _model_build_cover import CABINET_PAGES
from fransys.colours import BU

# the polygon fill and `#n` of one marker's written SVG
_MARKER = re.compile(r'class="marker"(?:(?!</g>).)*?<polygon [^>]*?(?:fill="([^"]*)")?/>\s*<text [^>]*>#(\d+)-', re.DOTALL)


@pytest.fixture(scope="module")
def tags() -> list[tuple[str, str, str]]:
    """(net number, fill, page) of every numbered reference marker written for one net wired over three sheets."""
    root = Path(tempfile.mkdtemp())
    d = fc_design("Tints", location="CAB", date="2026-10-15")
    cabinet = d.location("CAB", "Cabinet")
    with d.group("A", "Group A"):
        j1 = d.device("X1", "DEMO-CONN-2P")
    with d.group("B", "Group B") as b:
        j2 = d.device("X2", "DEMO-CONN-2P")
    with d.group("C", "Group C") as c:
        j3 = d.device("X3", "DEMO-CONN-2P")
    fr.layout.sheet(b)
    fr.layout.sheet(c)
    wire = (BU, 0.75)
    fr.series(j1.x1[2], j2.x1[2], wire=wire)
    fr.series(j2.x1[2], j3.x1[2], wire=wire)
    (root / "cover.md").write_text("# Tints\n", encoding="utf-8")
    result = fr.build(d, fr.document("cabinet", cabinet, pages=CABINET_PAGES, cover=root / "cover.md"))
    assert [f.code for f in result.findings if f.severity.name == "ERROR"] == []
    return [(m[2], m[1] or "", page) for page, svg in result.page_svgs.items() for m in _MARKER.finditer(svg)]


@pytest.mark.rule("REFERENCE-TINTS")
def test_the_two_ends_of_a_reference_share_a_fill_on_pages_of_one_net(tags: list[tuple[str, str, str]]) -> None:
    assert len({page for _, _, page in tags}) >= 3, "the fixture no longer cuts its net over three pages"
    for number in {n for n, _, _ in tags}:
        ends = [(tint, page) for n, tint, page in tags if n == number]
        assert len({page for _, page in ends}) == 2
        assert len({tint for tint, _ in ends}) == 1
        assert ends[0][0].startswith("#")


@pytest.mark.rule("REFERENCE-TINTS")
def test_a_net_on_three_pages_has_one_fill_on_all_of_them(tags: list[tuple[str, str, str]]) -> None:
    assert len({tint for _, tint, _ in tags}) == 1


@pytest.mark.rule("REFERENCE-TINTS")
def test_an_arrow_over_two_lanes_has_no_fill(tmp_path: Path) -> None:
    d = fc_design("Lanes", location="CAB", date="2026-10-15")
    feed, *fed = (d.device(f"Q{i}", "DEMO-MCB-2P") for i in range(17))
    fr.series(feed.main, fr.parallel(*(q.main for q in fed)), wire=2.5)
    (tmp_path / "cover.md").write_text("# Lanes\n", encoding="utf-8")
    result = fr.build(d, fr.document("cabinet", d.location("CAB", "Cabinet"), pages=CABINET_PAGES, cover=tmp_path / "cover.md"))
    fills = [m[1] for svg in result.page_svgs.values() for m in _MARKER.finditer(svg)]
    assert set(fills) == {"none"}, "an arrow of two nets is filled, or the fixture no longer cuts its two-pole feed"
