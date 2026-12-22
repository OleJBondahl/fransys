"""Field case: an unflagged N or 0 V bar bonded to PE. The bug: under hide_pe its wires and markings left the sheets silently (R6220)."""

lazy from pathlib import Path

import fransys as fr
from _drawn_pages import drawn_pages, markers_in
from _factory import built
from _model_build_cover import unit_document
from fransys.colours import BK, GNYE


def _ink(tmp_path: Path, *, bonded: bool) -> int:
    d = fr.design("demo_parts", location="CAB")
    strip = d.terminal_strip("XB", "DEMO-TB-2.5", pe="DEMO-TB-PE-2.5")
    bar, pe, g1 = strip.run("N", 3, bridged=True), strip.run("PE", 1), d.device("G1", "DEMO-PSU-24-PE")
    fr.series(g1.input.PE, pe[1].inner, wire=(GNYE, 1.5))
    fr.earth(pe[1].inner)
    fr.series((t1 := d.device("T1", "DEMO-TRAFO-400-230")).secondary.P_2U, g1.input.L, wire=(BK, 1.5))
    fr.series(t1.secondary.P_2V, bar[1].inner)
    fr.series(bar[2].inner, g1.input.N)
    if bonded:
        fr.series(bar[3].inner, pe[1].outer)
    (toml := tmp_path / "hide.toml").write_text("[export]\nhide_pe = true\n")
    pages = drawn_pages(built(d, unit_document(d.location("CAB", "Cabinet")), settings=fr.settings(toml), fresh=True).model)
    return sum(len(dr.wires) + len(markers_in(dr)) for dr in pages.values())


def test_an_n_pin_on_an_unflagged_bonded_n_bar_keeps_its_wire_and_marking_under_hide_pe(tmp_path: Path) -> None:
    assert _ink(tmp_path, bonded=True) == _ink(tmp_path, bonded=False)
