"""Field case: a controller box wired through a board's two connectors to contactor leads reached through one-terminal splice strips.
The bug: the reference flag at a row's start was not grown to whole cells, so the row's column stood two off the grid (WIRE_MEETS_NODE refused it).
Fixed by R5560: a marker's reach is grown to the wire pitch, its drawn outline stays as measured."""

from typing import NamedTuple

import fransys as fr
from _drawn_pages import drawn_pages, markers_in
from _factory import folded
from _model_build_cover import unit_document
from fransys.colours import BU, WH

from fransys_layout.geometry import WIRING_GRID

_CHANNELS = 4


class _Board(NamedTuple):
    j7: fr.Device
    j8: fr.Device


class _Io(NamedTuple):
    q: fr.Device


@fr.unit("board", revision=1, interface_version=1, date="2026-01-01", text="Board", by="XX")
def _board(d: fr.Design) -> _Board:
    base = d.device(None, "DEMO-BOARD-4J", name="board")
    j7 = d.device("X7", "DEMO-CONN-4P", parent=base, interface=True)
    j8 = d.device("X8", "DEMO-CONN-4P", parent=base, interface=True)
    for a, b in zip(j7.x1.terminals, j8.x1.terminals, strict=True):
        fr.series(a, b, wire=(WH, 0.5))
    return _Board(j7, j8)


@fr.unit("cabinet", revision=1, interface_version=1, date="2026-01-01", text="Cabinet", by="XX")
def _cabinet(d: fr.Design) -> _Io:
    with d.group("S1", "String 1"):
        board = d.add(_board, "B1")
        ctrl = d.device("A1", None, terminals=tuple(f"P{i}" for i in range(1, _CHANNELS + 1)), external=True)
        q1 = d.device("Q1", "DEMO-CTR-LEADS")
        q2 = d.device("Q2", "DEMO-CTR-LEADS")
        tails = (q1.coil.A1, q1.coil.A2, q2.coil.A1, q2.coil.A2)
        for k, tail in enumerate(tails, 1):
            strip = d.terminal_strip(f"XS1{k}", "DEMO-TB-2.5", 1)
            fr.series(board.j7.x1.terminals[k - 1], strip[1], tail, wire=(WH, 0.5))
            fr.series(getattr(ctrl, f"P{k}"), board.j8.x1.terminals[k - 1], wire=(BU, 0.25))
    return _Io(q1)


@folded
def _built() -> fr.BuildResult:
    d = fr.design("demo_parts")
    d.add(_cabinet, "U1")
    return fr.build(d, unit_document("cabinet"))


def test_every_connection_is_written_with_no_error() -> None:
    assert [f.code for f in _built().findings if f.severity == fr.Severity.ERROR] == []
    pages = drawn_pages(_built().model).values()
    assert max(i.y + i.h - o.y - o.h for d in pages for s in markers_in(d) if (o := s.outline) for _, i in s.slot_ink) <= 0


def test_every_wire_point_on_the_pages_stands_on_the_wiring_grid() -> None:
    off = [(w.net, p) for dr in drawn_pages(_built().model).values() for w in dr.wires for p in w.points if p[0] % WIRING_GRID or p[1] % WIRING_GRID]
    assert off == []
