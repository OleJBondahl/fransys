"""Field case: one isolator feeds 36 single-phase circuits spread over three phases, on three pages, and the middle page holds no pin of one pole.
The bug (R6544): that pole's lane ended in mid-air on the middle page. Fixed: BUNDLE-ARROW."""

from typing import Any, NamedTuple

import fransys as fr
import pytest
from _factory import folded
from _model_build_cover import unit_document


class _Io(NamedTuple):
    X: fr.TerminalStrip


@fr.unit("lane-board", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB", title="Board", number="B-1")
def _board(u: Any) -> _Io:
    x0 = u.terminal_strip("X0", "DEMO-TB-2.5", 4, interface=True)
    q1 = u.device("Q1", "DEMO-ISO-4P")
    fr.series(u.ac_supply("400V", 230, x0[1], x0[2], x0[3], n=x0[4]), q1.main, wire=16)
    for k in range(36):
        link = getattr(q1.main, ("2", "4", "6")[k % 3])
        for letter in "ABCD":
            breaker = u.device(f"F{101 + k}{letter}", "DEMO-MCB-C6")
            fr.series(link, breaker.element, wire=1.5)
            link = breaker.element
        fr.series(link, u.terminal_strip(f"X{k + 1}", "DEMO-TB-2.5", 2, interface=True), wire=1.5)
    return _Io(x0)


@folded
def _build() -> fr.BuildResult:
    (d := fr.design("demo_parts")).add(_board, "U1")
    return fr.build(d, unit_document("lane-board"))


@pytest.fixture
def drawn() -> tuple[int, tuple[fr.Finding, ...]]:
    """The page count and findings, built and drawn in setup: the CPU cap charges the test function only (decision 0222)."""
    result = _build()
    found = fr.check(result)
    return len(result.page_svgs), found


@pytest.mark.rule("BUNDLE-ARROW")
def test_every_wire_of_a_board_whose_middle_page_lacks_a_pole_is_drawn(drawn: tuple[int, tuple[fr.Finding, ...]]) -> None:
    """No lane stops at a page that holds none of its pins."""
    pages, found = drawn
    assert pages == 3
    assert not {f.code for f in found if f.severity.name == "ERROR"}
