"""Field case: a box's two pins feed a coil and a lamp in parallel, wired as a ring or as a star.
The bug: the two were folded into one column, so the box's reference stood at the coil although the conductor ends at the lamp.
Fixed by R6538: loads on a net that is drawn as a tag pair are not folded."""

from __future__ import annotations

from typing import TYPE_CHECKING

import fransys as fr
import pytest
from _core_solves import caught_solves
from _model_build_cover import CABINET_PAGES

from fransys_layout.core.topology import build_flow

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize(("shape", "folded"), [("ring", False), ("star", False), ("no_box", True)])
def test_a_load_on_a_cross_link_is_not_folded_and_keeps_its_own_pins(shape: str, folded: bool, tmp_path: Path) -> None:  # noqa: FBT001
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    with d.group("G", "Loads"):
        c = d.device("K1", "DEMO-RLY-2CO-24").coil
        k = d.device("K2", "DEMO-RLY-2CO-24").co_1
        lp = d.device("P2", "DEMO-LAMP-24").lamp
        foot = d.device("P3", "DEMO-LAMP-24").lamp
    with d.group("S", "Supply"):
        x = d.device("A1", None, terminals=("P", "M"), external=True)
    with d.group("W", "Wiring"):
        for a, b in {
            "ring": [(x.P, c.A1), (c.A1, lp[1]), (c.A2, lp[2]), (lp[2], x.M)],
            "star": [(x.P, c.A1), (c.A1, lp[1]), (x.M, c.A2), (x.M, lp[2])],
            "no_box": [(k[14], c.A1), (k[14], lp[1]), (c.A2, foot[1]), (lp[2], foot[1])],
        }[shape]:
            fr.series(a, b)
    cover = tmp_path / "cabinet.md"
    cover.write_text("# Cabinet\n", encoding="utf-8")
    result, caught = caught_solves(lambda: fr.build(d, fr.document("cab", cab, pages=CABINET_PAGES, cover=cover)))

    assert caught
    joined: set[str | None] = set()
    for problem, options, lay in caught:
        wired = {frozenset(pair) for pair in problem.facts.far_ends}
        assert wired <= {frozenset((a, b)) for a, b, _ in lay.carriers}
        for pins in [{e.pin for e in r.ends if e.pin} for r in lay.references]:
            assert all(any(frozenset((pin, other)) in wired for other in pins - {pin}) for pin in pins), pins
        flow = build_flow(problem, options)
        here = {e.net for col in flow.columns for e in (*col.heads, *col.feet) if e.is_join}
        assert here.isdisjoint(link.net for link in flow.cross_links if link.tagged)
        joined |= here
    assert bool(joined) is folded
    fr.write(result, tmp_path / "out", intermediates=tmp_path / "inter")
