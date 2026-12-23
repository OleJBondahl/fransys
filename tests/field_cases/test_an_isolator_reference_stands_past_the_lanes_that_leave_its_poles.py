"""Field case: a four-pole isolator feeds 33 protected circuits, balanced over its three phases.
The bug: the reference at its first pole asked too little room and stood blocked on the lanes leaving the other poles.
Fixed by R6689: the room is sized from a slot past every foreign wire."""

from __future__ import annotations

from typing import NamedTuple

import fransys as fr
import pytest


class Io(NamedTuple):
    supply: fr.TerminalStrip


def _board(u: fr.Design) -> Io:
    """Supply strip, isolator, and per circuit three breakers in series to an outgoing strip."""
    supply = u.terminal_strip("X0", "DEMO-TB-2.5", 4, interface=True)
    q1 = u.device("Q1", "DEMO-ISO-4P")
    fr.series(u.ac_supply("400V", 230, supply[1], supply[2], supply[3], n=supply[4]), q1.main, wire=16)
    for k in range(33):
        breaker = u.device(f"F{101 + k}", "DEMO-MCB-C6")
        second = u.device(f"S{101 + k}", "DEMO-MCB-C6")
        third = u.device(f"T{101 + k}", "DEMO-MCB-C6")
        outgoing = u.terminal_strip(f"X{k + 1}", "DEMO-TB-2.5", 2, interface=True)
        fr.series(getattr(q1.main, ("2", "4", "6")[k % 3]), breaker.element[1], wire=1.5)
        fr.series(breaker.element, second.element, wire=1.5)
        fr.series(second.element, third.element, wire=1.5)
        fr.series(third.element, outgoing, wire=1.5)
    return Io(supply)


@pytest.fixture(scope="module")
def result(tmp_path_factory: pytest.TempPathFactory) -> fr.BuildResult:
    d = fr.design("demo_parts")
    unit = fr.unit("board", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB", title="Board", number="B-1")
    d.add(unit(_board), "U1")
    cover = tmp_path_factory.mktemp("isolator") / "cabinet.md"
    cover.write_text("# Cabinet\n", encoding="utf-8")
    return fr.build(d, fr.document(fr.DocumentPreset.CABINET_SCHEMATIC, "board", cover=cover))


def test_the_isolators_reference_is_not_blocked_on_its_own_lanes(result: fr.BuildResult) -> None:
    findings = fr.check(result)

    blocked = [f.message for f in findings if f.code == "REFERENCE_STOOD_BLOCKED"]
    assert [m for m in blocked if "tag marker at -U1-Q1/1.out" in m] == []
    assert sum(f.code == "WIRE_OVER_REFERENCE" for f in findings) <= 1  # one stands on its own stem
