"""Field case: a connector box stands in one row with a breaker wired to pins 1 and 2 of another connector.
The bug: that breaker's column was read as standing on this box's pins 1 and 2 too, so pins 2 to 7 printed outside the outline (R7088)."""

from typing import NamedTuple

import fransys as fr
import pytest
from _drawn_pages import drawn_pages
from _model_build_cover import unit_document
from fransys.colours import BU


class Board(NamedTuple):
    X: fr.Device


@fr.unit("demo-board", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")
def board(u: fr.Design) -> Board:
    x3, x5 = u.device("X3", "DEMO-PLUG-8"), u.device("X5", "DEMO-CONN-4P")
    q1 = u.device("Q1", "DEMO-MCB-2P")
    x1 = u.device("X1", "DEMO-HSG-4F", interface=True)
    x10 = u.terminal_strip("X10", "DEMO-TB-2.5", 4)
    for a, b in ((x5.x1[1], q1.main[1]), (x5.x1[2], q1.main[3]), (q1.main[2], x3.x1[7]), (q1.main[4], x3.x1[6])):
        fr.series(a, b, wire=(BU, 0.5))
    fr.series(x1.x1[1], x10[1], x3.x1[8], wire=(BU, 0.5))
    return Board(x1)


@pytest.mark.rule("BOX-BY-ITS-PINS")
def test_every_box_prints_its_pins_inside_its_outline_in_marking_order() -> None:
    d = fr.design("demo_parts", location="CAB")
    result = fr.build(d, unit_document(d.add(board, "U1")))
    boxes = [s for p in drawn_pages(result.model).values() for s in p.symbols if s.key == "generic-box"]
    pins = []
    for box in boxes:
        ink, body = dict(box.slot_ink), box.outline
        assert body is not None
        marks = sorted((ink[k].y, ink[k].x, int(t), ink[k].w) for k, t in box.slots if t.isdigit())
        assert all(body.x <= x and x + w <= body.x + body.w for _, x, _, w in marks), marks
        assert [(y, n) for y, _, n, _ in marks] == sorted((y, n) for y, _, n, _ in marks), marks
        pins += [n for _, _, n, _ in marks]
    assert pins.count(8) == 1, pins  # only -X3 has a pin 8: it was read
