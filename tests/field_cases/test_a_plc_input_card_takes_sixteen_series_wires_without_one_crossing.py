"""Field case: sixteen normally closed buttons in series, each to its own channel pin of one input module, fed from 24 V.
The bug: the buttons sat in one row in tag order while the channels printed in their own order, so 84 wires crossed.
Fixed by el-0011 (spec SWITCHES SW8 row P7.6), the card's pins spread to the pitch of the columns hung under them, so no wire crosses."""

from collections import Counter
from itertools import combinations, pairwise
from typing import TYPE_CHECKING, Any

import fransys as fr
from _model_build_cover import CABINET_PAGES
from _page_drawings import page_drawings
from fransys.colours import BU

from fransys_model.layout import PowerSymbol, layout_of

if TYPE_CHECKING:
    from pathlib import Path

BUTTONS = 16


def input_card_case_drafts(cover: Path) -> tuple[fr.Design, Any]:
    """The design and cabinet document of the sixteen series buttons and the one card."""
    d = fr.design("demo_parts", location="C1")
    cabinet = d.location("C1", "Cabinet")
    live = d.terminal_strip("X1", "DEMO-TB-2.5", BUTTONS + 1).run(
        "P", BUTTONS + 1, bridged=True, rail=fr.L_PLUS
    )  # a point takes one conductor: the supply and one per button
    zero = d.terminal_strip("X2", "DEMO-TB-2.5", 2).run("M", 2, bridged=True, rail=fr.M)
    d.dc_supply("24VDC", plus=live[1], minus=zero[1], voltage=24)
    card = d.device("A1", "DEMO-PLC-DI-16")
    for n in range(1, BUTTONS + 1):
        button = d.device(f"S{n}", "DEMO-PB-NC")
        button.sw.plc(fr.DI, f"Button {n}")
        fr.series(live, button.sw, getattr(card, f"di_{n}"), wire=(BU, 0.75))
    cover.write_text("# Cabinet\n", encoding="utf-8")
    return d, fr.document("cabinet", cabinet, pages=CABINET_PAGES, cover=cover)


def _segments(points: tuple[Any, ...]) -> list[tuple[tuple[int, int], tuple[int, int]]]:
    return list(pairwise(points))


def _cross(a: tuple[tuple[float, float], tuple[float, float]], b: tuple[tuple[float, float], tuple[float, float]]) -> bool:
    """Whether a horizontal and a vertical segment meet strictly inside both."""
    (ax0, ay0), (ax1, ay1) = a
    (bx0, by0), (bx1, by1) = b
    if ay0 == ay1 and bx0 == bx1:
        return min(ax0, ax1) < bx0 < max(ax0, ax1) and min(by0, by1) < ay0 < max(by0, by1)
    if ax0 == ax1 and by0 == by1:
        return _cross(b, a)
    return False


def crossings(result: fr.BuildResult) -> int:
    """The wire-over-wire crossings of the core path's drawings, page by page."""
    total = 0
    for drawing in page_drawings(result).values():
        wires = [_segments(w.points) for w in drawing.wires]
        total += sum(_cross(s, t) for one, two in combinations(wires, 2) for s in one for t in two)
    return total


def drawn_wires(result: fr.BuildResult) -> int:
    """The wires the core path drew, all pages."""
    return sum(len(drawing.wires) for drawing in page_drawings(result).values())


def test_sixteen_series_buttons_to_a_card_cross_no_wire(tmp_path: Path) -> None:
    d, document = input_card_case_drafts(tmp_path / "cover.md")
    result = fr.build(d, document)
    assert crossings(result) == 0
    leads = len(layout_of(result.model, PowerSymbol))  # one lead per power symbol (el-0045)
    assert drawn_wires(result) == BUTTONS + leads, "one wire per button, one lead per power symbol"
    left_out = [f.message for f in result.findings if f.code == "NODE_NOT_DRAWN"]
    assert left_out == []
    # the 16 feed points of the flagged 24 V rail draw as power symbols; the rail's own terminals are the supply, no ground (el-0020)
    assert Counter(p.symbol for p in layout_of(result.model, PowerSymbol).values()) == {"power-supply": BUTTONS}
