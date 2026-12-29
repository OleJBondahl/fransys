"""Field case: a cabinet feeds a nested board's header through a mated plug, every pin on 24 V or 0 V, nothing wired behind it.
The bug: the header's pins stood no symbol and were in no net, so its drawing set got no page and each pin was CONNECTION_NOT_DRAWN."""

from typing import NamedTuple

import fransys as fr
from _model_build_cover import unit_document
from fransys.colours import BU


class _Inlet(NamedTuple):
    J1: fr.Device


class _Cab(NamedTuple):
    X9: object


@fr.unit("demo-inlet-board", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")
def _board(u: fr.Design) -> _Inlet:
    return _Inlet(u.device("J1", "DEMO-HSG-4M", interface=True))


@fr.unit("demo-inlet-cab", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")
def _cab(u: fr.Design) -> _Cab:
    strip = u.terminal_strip("X9", "DEMO-TB-2.5", 2)
    u.dc_supply("24VDC", plus=strip[1], minus=strip[2], voltage=24)
    plug = u.device("P1", "DEMO-HSG-4F")
    fr.mate(plug, u.add(_board, "A1").J1)
    for pin, terminal in ((1, 1), (2, 2), (3, 1), (4, 2)):
        fr.series(strip[terminal].inner, plug.x1[pin], wire=(BU, 0.5))
    return _Cab(strip)


def test_a_header_whose_every_pin_is_fed_through_its_mate_is_drawn() -> None:
    design = fr.design("demo_parts")
    result = fr.build(design, unit_document(design.add(_cab, "C1")))
    assert [(f.code, f.message) for f in result.findings if f.severity is fr.Severity.ERROR or f.code == "PLACEMENT_PROBLEM"] == []
