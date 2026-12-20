"""BOX-HIDE-PE (R5553, R5555): `[export] hide_pe` leaves a PE pin off a generic box and a plain symbol, and keeps an N pin bonded to PE."""

from collections import Counter
from typing import Any
lazy from pathlib import Path

import fransys as fr
import pytest
from _drawn_pages import drawn_pages
from _factory import built
from _model_build_cover import unit_document
from fransys.colours import BK, GNYE
from test_drawn_netlist import _hidden_pe_design

from electrical_symbols import GENERIC_BOX_KEY


def _box(case: str) -> tuple[Any, Any]:
    """A supply box fed at L and N; `case` wires its PE pin to an unflagged PE terminal, or its N pin to an N bar bonded to PE."""
    d = fr.design("demo_parts", location="CAB")
    x0 = d.terminal_strip("X3", "DEMO-TB-2.5-TWIN")
    ac = d.ac_supply("230V", "230", x0[1], x0[2], x0[3], n=x0[4] if case == "pe" else None)
    pe = d.terminal_strip("PE", "DEMO-TB-2.5", pe="DEMO-TB-PE-2.5").run("PE", 2, bridged=True, rail=fr.PE if case == "n" else None)
    fr.earth(pe[2].inner if case == "pe" else pe[1])
    g1 = d.device("G1", "DEMO-PSU-24-PE")
    fr.series(ac.L1, g1.input.L, wire=(BK, 1.5))
    if case == "pe":
        fr.series(ac.N, g1.input.N, wire=(BK, 1.5))
        fr.series(g1.input["PE"], pe[1].inner, wire=(GNYE, 1.5))
    else:
        n_bar = d.terminal_strip("X2", "DEMO-TB-2.5", 2).run("N", 2, bridged=True, rail=fr.N if case == "n" else None)
        fr.series(n_bar[2].inner, g1.input.N, wire=(BK, 1.5))
        fr.series(n_bar[1].inner, pe[2].inner, wire=(GNYE, 1.5))
    return d, d.location("CAB", "Cabinet")


def _marks(tmp_path: Path, make: Any, hide: str) -> tuple[Any, set[str]]:
    (tmp_path / f"{hide}.toml").write_text(f"[export]\nhide_pe = {hide}\n")
    d, cab = make()
    r = built(d, unit_document(cab), settings=fr.settings(tmp_path / f"{hide}.toml"), fresh=True)
    return r, {
        n for dr in drawn_pages(r.model).values() for s in dr.symbols for n, t in s.slots if t and (s.key == GENERIC_BOX_KEY or n == "marking.pe")
    }


@pytest.mark.rule("G08-POWER")
@pytest.mark.parametrize(
    ("make", "slot"), [(lambda: _box("pe"), "marking.input.PE"), (lambda: _hidden_pe_design(rail=False), "marking.pe")], ids=["box", "plain"]
)
def test_a_pe_pin_wired_to_an_unflagged_pe_terminal_prints_no_marking_under_hide_pe(tmp_path: Path, make: Any, slot: str) -> None:
    (off, off_marks), (on, on_marks) = _marks(tmp_path, make, "false"), _marks(tmp_path, make, "true")
    assert slot in off_marks - on_marks
    assert not Counter(f.code for f in on.findings) - Counter(f.code for f in off.findings)


@pytest.mark.rule("G08-POWER")
def test_an_n_pin_on_a_flagged_n_rail_bonded_to_pe_keeps_its_pin_and_marking(tmp_path: Path) -> None:
    assert "marking.input.N" in _marks(tmp_path, lambda: _box("n"), "true")[1]
