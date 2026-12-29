"""Field case: a terminal's where line names a cable and prints shorter than its reserve; the name stands at its own terminal."""

from typing import NamedTuple

import fransys as fr
from _drawn_pages import drawn_pages
from _expected_codes import expect_codes
from _model_build_cover import CABINET_PAGES
from fransys.colours import BU


class _Strip(NamedTuple):
    run: fr.TerminalStrip


@fr.unit("demo-strip", revision=1, interface_version=1, date="2026-12-28", text="1", by="AB")
def _strip(d: fr.Design) -> _Strip:
    strip = d.terminal_strip("X1", "DEMO-TB-2.5", interface=True)
    run, back = strip.run("1", 2, bridged=True), strip.run("2", 1)
    d.dc_supply("24VDC", plus=run[1].inner, minus=back[1].inner, voltage=24)
    for i in (1, 2):
        fr.series(run[i].inner, d.device(f"H{i}", "DEMO-LAMP-24").lamp, back[1].inner, wire=(BU, 0.5))
    return _Strip(run)


def test_a_name_left_of_its_terminal_stands_at_it(tmp_path) -> None:
    d = fr.design("demo_parts", location="CAB")
    supply = d.dc_supply("24VDC", d.device("G1", "DEMO-PSU-24"))
    unit = d.add(_strip, "U1")
    cable = d.cable("W1", "DEMO-CBL-4G1.5", length_m=2)
    for i in (1, 2):
        cable.core(i, supply.plus.pin, unit.run[i].outer)
    cover = tmp_path / "cabinet.md"
    cover.write_text("# Cabinet\n", encoding="utf-8")
    built = fr.build(d, fr.document("cab", d.location("CAB", "Cabinet"), pages=CABINET_PAGES, cover=cover))
    expect_codes(built, "CABLE_CORES_FEWER", "UNPRINTED_SET")
    gaps = []
    for page in drawn_pages(built.model).values():
        bodies = {s.id: s.outline for s in page.symbols if s.outline is not None}
        owners = {t.owner for t in page.texts if t.owner and t.kind == "WHERE" and t.text.startswith("-W1 ")}
        gaps.extend(bodies[o].x - max(t.box.x + t.box.w for t in page.texts if t.owner == o) for o in owners)
    assert gaps
    assert set(gaps) == {0}, gaps
