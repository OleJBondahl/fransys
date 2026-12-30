"""FRAME-LOST-IN-SECOND-PLACEMENT (R7552): a unit frame left with no room by `widen`'s placement gets its room in a new round."""

from typing import NamedTuple

import fransys as fr
import pytest
from _drawn_pages import drawn_pages
from _model_build_cover import unit_document
from fransys.colours import BU, WH

# (number, connector, pin, runs to a l=lamp, s=strip terminal or r=relay coil) of each wired board pin
_PLAN = ((3, 0, 2, "l"), (4, 0, 3, "s"), (6, 1, 1, "l"), (8, 1, 3, "l"), (10, 2, 1, "l"), (11, 2, 2, "s"), (12, 2, 3, "r"), (14, 3, 1, "l"))


class _Unit(NamedTuple):
    x: tuple[object, ...]


@fr.unit("demo-control-control-control-control-board", revision=1, interface_version=1, date="2026-01-01", text="Board", by="XX")
def _board(u):
    base = u.device(None, "DEMO-BOARD-4J", name="board")
    parts = ("DEMO-CONN-4P", "DEMO-CONN-4P", "DEMO-CONN-4P", "DEMO-CONN-2P")
    return _Unit(tuple(u.device(f"X{i + 1}", p, parent=base, interface=True) for i, p in enumerate(parts)))


@fr.unit("demo-terminal-board", revision=1, interface_version=1, date="2026-01-01", text="Terminals", by="XX")
def _terminals(u):
    return _Unit((u.terminal_strip("X1", "DEMO-TB-2.5", interface=True).run("1", 3),))


@fr.unit("cabinet", revision=1, interface_version=1, date="2026-01-01", text="Cabinet", by="XX")
def _cabinet(u):
    feed, common = u.terminal_strip("X100", "DEMO-TB-2.5"), u.terminal_strip("X101", "DEMO-TB-2.5")
    with u.group("S1", "String 1"):
        board, terminals = u.add(_board, "B11"), u.add(_terminals, "B12")
        for n, c, t, kind in _PLAN:
            pin = board.x[c].x1.terminals[t]
            if kind == "s":
                fr.series(feed.run(f"{n}", 1)[1].inner, pin, wire=(WH, 0.5))
                continue
            load = u.device(f"H{n}", "DEMO-LAMP-24").lamp if kind == "l" else u.device(f"Q{n}", "DEMO-CTR-LEADS").coil
            fr.series(pin, load[1] if kind == "l" else load.A1, wire=(WH, 0.5))
            fr.series(load[2] if kind == "l" else load.A2, common.run(f"{n}", 1)[1].inner, wire=(BU, 0.5))
        for i in (1, 2, 3):
            fr.series(terminals.x[0][i].outer, feed.run(f"H1{i}", 1)[1].inner, wire=(BU, 1.5))
    return _Unit(())


@pytest.mark.rule("UNIT-OUTLINE")
def test_a_frame_widen_leaves_with_no_room_grows_and_is_placed_again():
    design = fr.design("demo_parts")
    design.add(_cabinet, "U1")
    built = fr.build(design, unit_document("cabinet"))
    assert [f.code for f in built.findings if f.severity is fr.Severity.ERROR] == []
    assert len({o.label.text.split()[0] for d in drawn_pages(built.model).values() for o in d.outlines if o.label}) == 2  # both boards
