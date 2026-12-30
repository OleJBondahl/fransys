"""Two long series chains, each with its own coil, draw one page."""

import fransys as fr
from _model_build_cover import CABINET_PAGES
from fransys.colours import RD


def test_two_long_series_chains_draw_one_page(tmp_path) -> None:
    d = fr.design("demo_parts", location="CAB")
    g = d.device("G1", "DEMO-PSU-24")
    for n in (1, 2):
        contacts = [d.device(f"S{n}{i:02d}", "DEMO-CTR-BLOCK-1NO1NC").make for i in range(29)]
        fr.series(getattr(g.output, "+"), *contacts, d.device(f"K{n}", "DEMO-RLY-2CO-24").coil, getattr(g.output, "-"), wire=(RD, 1))
    (cover := tmp_path / "cover.md").write_text("# Cabinet\n", encoding="utf-8")
    result = fr.build(fr.parts("demo_parts"), d.draft(), fr.document("CAB", d.location("CAB", "Cabinet"), pages=CABINET_PAGES, cover=cover))
    assert not [f for f in result.findings if "ERROR" in str(f.severity)]
    assert len(result.drawings) == 1
