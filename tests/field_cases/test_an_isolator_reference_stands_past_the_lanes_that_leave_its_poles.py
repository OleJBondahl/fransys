"""Field case: a four-pole isolator feeds 33 protected circuits, balanced over its three phases.
The bug: the reference at its first pole asked too little room and stood blocked on the lanes leaving the other poles.
Fixed by R6689: the room is sized from a slot past every foreign wire. At 27 circuits a reference pair joined no conductor (R7425)."""

from __future__ import annotations

from typing import NamedTuple
lazy from pathlib import Path

import fransys as fr
from _model_build_cover import CABINET_PAGES
from _reference_pairs import loose_pairs


class Io(NamedTuple):
    supply: fr.TerminalStrip


def _board(u: fr.Design, circuits: int) -> Io:
    """Supply strip, isolator, and per circuit three breakers in series to an outgoing strip."""
    supply = u.terminal_strip("X0", "DEMO-TB-2.5", 4, interface=True)
    q1 = u.device("Q1", "DEMO-ISO-4P")
    fr.series(u.ac_supply("400V", 230, supply[1], supply[2], supply[3], n=supply[4]), q1.main, wire=16)
    for k in range(circuits):
        breaker = u.device(f"F{101 + k}", "DEMO-MCB-C6")
        second = u.device(f"S{101 + k}", "DEMO-MCB-C6")
        third = u.device(f"T{101 + k}", "DEMO-MCB-C6")
        outgoing = u.terminal_strip(f"X{k + 1}", "DEMO-TB-2.5", 2, interface=True)
        fr.series(getattr(q1.main, ("2", "4", "6")[k % 3]), breaker.element[1], wire=1.5)
        fr.series(breaker.element, second.element, wire=1.5)
        fr.series(second.element, third.element, wire=1.5)
        fr.series(third.element, outgoing, wire=1.5)
    return Io(supply)


def _built(circuits: int, folder: Path) -> fr.BuildResult:
    d = fr.design("demo_parts")
    unit = fr.unit("board", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB", title="Board", number="B-1")
    d.add(unit(lambda u: _board(u, circuits)), "U1")
    cover = folder / "cabinet.md"
    cover.write_text("# Cabinet\n", encoding="utf-8")
    return fr.build(d, fr.document("board", "board", pages=CABINET_PAGES, cover=cover))


def test_the_isolators_reference_is_not_blocked_on_its_own_lanes(tmp_path: Path) -> None:
    findings = fr.check(_built(33, tmp_path))

    assert sum(f.code == "WIRE_OVER_REFERENCE" for f in findings) <= 1  # one stands on its own stem


def test_a_board_of_twenty_seven_circuits_prints_only_pairs_that_are_conductors(tmp_path: Path) -> None:
    built = _built(27, tmp_path)
    assert [f.message for f in fr.check(built) if f.severity is fr.Severity.ERROR] == []
    assert loose_pairs(built.model) == []
