"""Field case: a plug mated to a board header, every one of its pins one supply potential, the board wiring it through a second header.
The bug: no net and no anchor touched the plug, so both el homes of that rule dropped it: it stood on no page, eight CONNECTION_NOT_DRAWN."""

from typing import NamedTuple

import fransys as fr
from _model_build_cover import unit_document


class _Board(NamedTuple):
    J1: fr.Device
    J2: fr.Device


class _Cab(NamedTuple):
    G1: fr.Device


@fr.unit("demo-link-board", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")
def _board(u: fr.Design) -> _Board:
    j1 = u.device("J1", "DEMO-HSG-4M", interface=True)
    j2 = u.device("J2", "DEMO-HSG-4M", interface=True)
    fr.series(j1.x1[1], j2.x1[1], wire=("BU", 0.5))
    for pin in (1, 2, 3):
        fr.series(j2.x1[pin], j2.x1[pin + 1], wire=("BU", 0.5))
    return _Board(j1, j2)


@fr.unit("demo-link-cab", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")
def _cab(u: fr.Design) -> _Cab:
    psu = u.device("G1", "DEMO-PSU-24")
    supply = u.dc_supply("24VDC", psu)
    board = u.add(_board, "A1")
    first = u.device("X1", "DEMO-HSG-4F")
    fr.mate(first, board.J1)
    fr.mate(u.device("X2", "DEMO-HSG-4F"), board.J2)
    fr.series(supply.plus, first.x1[1], wire=("BU", 0.5))
    return _Cab(psu)


def test_a_plug_whose_every_pin_is_on_one_supply_is_drawn() -> None:
    design = fr.design("demo_parts")
    result = fr.build(design, unit_document(design.add(_cab, "C1")))
    assert [f.code for f in result.findings if f.severity is fr.Severity.ERROR] == []
