"""Field case: two connector boards mounted on a board keep their labels inside the frame (LABEL-LADDER).
The bug: their boxes are solved narrower than their symbols, so a blocked label's room ask came out short and both were LABEL_NO_ROOM.
Fixed by `widen_rounds.in_symbol_width`."""

from typing import Any, NamedTuple

import fransys as fr
from _drawn_pages import drawn_pages
from _factory import folded
from _model_build_cover import unit_document
from fransys.colours import BK

_WIRE = (BK, 0.5)
_META: dict[str, Any] = {"revision": 1, "interface_version": 1, "date": "2026-01-01", "text": "first", "by": "AB"}


class _Mounted(NamedTuple):
    X7: fr.Device
    X8: fr.Device


class _Cab(NamedTuple):
    X1: fr.TerminalStrip


@fr.unit("demo-carrier", **_META)
def _board(d: fr.Design) -> _Mounted:
    pcb = d.device("A1", "DEMO-PCB-IO")
    return _Mounted(*(d.device(tag, "DEMO-BOARD-4J", parent=pcb, interface=True) for tag in ("X7", "X8")))


@fr.unit("demo-carrier-cab", **_META)
def _cab(d: fr.Design) -> _Cab:
    x1 = d.terminal_strip("X1", "DEMO-TB-2.5", interface=True)
    pos = x1.run("P", 1)[1]
    board = d.add(_board, "U1")
    source = d.device("X2", "DEMO-CONN-2P", interface=True)
    fuse = d.device("F1", "DEMO-FUSE-DC-160")
    contactor = d.device("Q1", "DEMO-CONTACTOR-DC")
    fr.series(source.x1[1], fuse.element[1], wire=_WIRE)
    fr.series(fuse.element[2], contactor.pole[1], wire=_WIRE)
    fr.series(contactor.pole[2], pos.inner, wire=_WIRE)
    fr.series(fuse.element[2], board.X7.j1[2], wire=_WIRE)
    fr.series(board.X8.j1[2], pos.inner, wire=_WIRE)
    return _Cab(x1)


@folded
def _built() -> fr.BuildResult:
    d = fr.design("demo_parts")
    d.add(_cab, "C1", location=None)
    return fr.build(d, unit_document("demo-carrier-cab"))


def test_both_board_labels_find_their_room_and_the_set_is_not_refused() -> None:
    result = _built()
    assert [f.code for f in result.findings if f.severity.name == "ERROR"] == []
    assert "WIRE_AS_REFERENCE" not in [f.code for f in result.findings]
    texts = [t.text for drawing in drawn_pages(result.model).values() for t in drawing.texts]
    assert all(any(text.startswith(tag) for text in texts) for tag in ("-U1-X7", "-U1-X8")), texts
