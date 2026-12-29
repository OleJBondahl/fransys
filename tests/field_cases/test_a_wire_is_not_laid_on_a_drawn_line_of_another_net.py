"""Field case (R7176): a contact feeds a coil through both its pins; a spare relay's contact pins are bridged.
The bug: a lift forgot a drawn trunk, so the next wire lay on it and showed a short."""

from itertools import permutations

import fransys as fr
import pytest
from _model_build_cover import SYSTEM_PAGES


@pytest.mark.parametrize("tags", list(permutations(("K1", "K2", "K3"))))
def test_no_wire_is_laid_on_a_drawn_line_of_another_net(tags, tmp_path) -> None:
    d = fr.design("demo_parts")
    d.project(title="Lift", number="P-1", customer="Demo Co", revision=1, author="AB")
    d.revision(1, date="2026-01-01", text="first", created="AB")
    strip = d.terminal_strip("X1", "DEMO-TB-2.5-TWIN", 4, external=True)
    relays = {tag: d.device(tag, "DEMO-RLY-2CO-24") for tag in ("K1", "K2", "K3")}
    feed, coil, spare = (relays[tag] for tag in tags)
    fr.series(strip[1].outer, feed.co_1[11], coil.coil.A1, feed.co_1[12])
    fr.series(spare.co_1[12], spare.co_1[14], spare.co_2[22])
    fr.series(coil.coil.A2, spare.coil.A2, strip[2].outer)
    (tmp_path / "cover.md").write_text("# cover\n", encoding="utf-8")
    out = fr.build(d, fr.document("system", None, pages=SYSTEM_PAGES, cover=tmp_path / "cover.md"))
    assert not {f.code for f in out.findings} & {"DRAWING_SHORTS_NODES", "INK_WITHOUT_CONDUCTOR", "MISSING_JUNCTION_DOT"}
