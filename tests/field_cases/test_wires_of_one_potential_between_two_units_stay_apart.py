"""Field case: a rack and a board, each a unit with an interface strip, joined by cable cores; the board feeds its cores from a bridged run.
A net the two drawing sets share was drawn as one wire where no conductor runs (R6676); each piece now keeps to its own wires."""

from pathlib import Path
from tempfile import mkdtemp
from typing import Any, NamedTuple

import fransys as fr
from _drawn_pages import drawn_pages
from _model_build_cover import CABINET_PAGES
from fransys.colours import BK, RD

_LINES = 2


class _Lines(NamedTuple):
    lines: tuple[fr.Run, ...]


class _Nothing(NamedTuple):
    pass


def _interface_strip(u: Any) -> Any:
    strip = u.terminal_strip("X1", "DEMO-TB-2.5", interface=True)
    runs = tuple(strip.run(f"LINE{n}", 2) for n in range(1, _LINES + 1))
    for run in runs:
        run[1], run[2]
    return runs


@fr.unit("demo-board-side", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB", title="Two sides", number="DB-1")
def _board(u: Any) -> _Lines:
    runs = _interface_strip(u)
    supply = u.terminal_strip("X2", "DEMO-TB-2.5")
    plus, gnd = supply.run("24V", _LINES, bridged=True), supply.run("GND", _LINES, bridged=True)
    for run in runs:
        fr.series(plus, run[1], wire=(RD, 0.5))
        fr.series(run[2], gnd, wire=(BK, 0.5))
    return _Lines(runs)


@fr.unit("demo-rack-side", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB", title="Two sides", number="DR-1")
def _rack(u: Any) -> _Lines:
    return _Lines(_interface_strip(u))


@fr.unit("demo-two-sides", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB", title="Two sides", number="DS-1")
def _system(u: Any) -> _Nothing:
    board, rack = u.add(_board, "A1"), u.add(_rack, "A2")
    for n, (near, far) in enumerate(zip(rack.lines, board.lines, strict=True), start=1):
        cable = u.cable(f"W{n}", "DEMO-CBL-3X0.34")
        fr.pair((near[1], near[2]), cable, (far[1], far[2]))
        cable.spare()
    return _Nothing()


def test_each_core_is_drawn_and_no_wire_joins_pins_without_a_conductor() -> None:
    d = fr.design("demo_parts")
    d.add(_system, "U1")
    cover = Path(mkdtemp()) / "cover.md"
    cover.write_text("# Two sides\n", encoding="utf-8")
    result = fr.build(d, fr.document("demo-two-sides", "demo-two-sides", pages=CABINET_PAGES, cover=cover))

    codes = {f.code for f in fr.check(result)}
    assert not codes & {"INK_WITHOUT_CONDUCTOR", "CONNECTION_NOT_DRAWN", "CONNECTION_NOT_ACCOUNTED", "OVERLAP"}
    assert drawn_pages(result.model)
