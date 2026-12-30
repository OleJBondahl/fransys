"""Field case: four RCDs on one feed, each with three single-pole breakers and a three-pole one, the RCD tags sorting after the breaker tags.
The bug (R6509): a bundle lane was dropped at a row that holds none of its pins, so a wire ended in mid-air. Fixed: BUNDLE-ARROW."""

from typing import Any, NamedTuple

import fransys as fr
import pytest
from _factory import folded
from _field_designs import drawn_findings
from _model_build_cover import unit_document
from _reference_pairs import loose_pairs


class _Io(NamedTuple):
    X: fr.TerminalStrip


@fr.unit("rcd-board", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB", title="Board", number="B-1")
def _board(u: Any) -> _Io:
    x0 = u.terminal_strip("X0", "DEMO-TB-2.5", 4, interface=True)
    q1 = u.device("Q1", "DEMO-ISO-4P")
    fr.series(u.ac_supply("400V", 230, x0[1], x0[2], x0[3], n=x0[4]), q1.main, wire=16)
    rcds = [u.device(f"Z{g}", "DEMO-RCD-4P-40-30") for g in range(1, 5)]
    fr.series(q1.main, fr.parallel(*(r.element for r in rcds)), wire=10)
    for g, rcd in enumerate(rcds):
        neutral = u.terminal_strip(f"N{g + 1}", "DEMO-TB-2.5", 4).run("N", 4, bridged=True)
        fr.series(rcd.element.N2, neutral[1], wire=1.5)
        for k, pin in enumerate(("2", "4", "6"), start=1):
            breaker = u.device(f"F{100 + 4 * g + k}", "DEMO-MCB-C6")
            strip = u.terminal_strip(f"X{4 * g + k}", "DEMO-TB-2.5", 2, interface=True)
            fr.series(getattr(rcd.element, pin), breaker.element[1], wire=1.5)
            fr.series(breaker.element, strip, wire=1.5)
            fr.series(neutral[k + 1], strip[2].inner, wire=1.5)
        breaker = u.device(f"F{104 + 4 * g}", "DEMO-MCB-3PN-C16")
        fr.series(rcd.element, breaker.element, u.terminal_strip(f"X{4 * g + 4}", "DEMO-TB-2.5", 4, interface=True), wire=2.5)
    return _Io(x0)


@folded
def _build() -> fr.BuildResult:
    (d := fr.design("demo_parts")).add(_board, "U1")
    return fr.build(d, unit_document("rcd-board"))


@pytest.mark.rule("BUNDLE-ARROW")
def test_every_wire_of_a_board_whose_rcds_sort_after_its_breakers_is_drawn() -> None:
    """No lane stops at a row that holds none of its pins, and no reference pair joins two pins that no conductor joins (R7425)."""
    broken = {"CONNECTION_NOT_ACCOUNTED", "CONNECTION_NOT_DRAWN", "DANGLING_WIRE_END", "REFERENCE_NOT_READABLE"}
    assert broken.isdisjoint(f.code for f in drawn_findings(_build()))
    assert loose_pairs(_build().model) == []
