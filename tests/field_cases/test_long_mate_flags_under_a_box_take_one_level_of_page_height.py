"""Field case: four long mate flags under a plug whose first pin feeds a stack of a terminal, a contact and a second terminal.
The bug: the row held two levels of flags and drew one, so it was 0.25 G higher than the page and the set was not drawn (PAGE_OVERFLOW)."""

from typing import NamedTuple

import fransys as fr
from _model_build_cover import unit_document

WIRE = ("BU", 0.5)


class _Port(NamedTuple):
    X: fr.Device


@fr.unit("demo-board", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")
def _board(u: fr.Design) -> _Port:
    return _Port(u.device("J1", "DEMO-HSG-4M", interface=True))


@fr.unit("demo-stack", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")
def _stack(u: fr.Design) -> _Port:
    outlet, breaker = u.device("X5", "DEMO-CONN-4P"), u.device("Q1", "DEMO-MCB-2P")
    small, plug = u.device("X4", "DEMO-CONN-2P"), u.device("X1", "DEMO-HSG-4F", interface=True)
    lower, upper = u.terminal_strip("X10", "DEMO-TB-2.5", 4), u.terminal_strip("X11", "DEMO-TB-2.5", 4)
    k1, k2 = u.device("K1", "DEMO-RLY-2CO-24"), u.device("K2", "DEMO-RLY-2CO-24")
    big = u.device("X3", "DEMO-PLUG-8")
    fr.series(plug.x1[1], lower[1], k1.co_2[21], wire=WIRE)
    fr.series(k1.co_2[24], upper[2], breaker.main[4], wire=WIRE)
    fr.series(plug.x1[3], upper[1], outlet.x1[4], wire=WIRE)
    fr.earth(plug.x1[2])
    for relay, pins in ((k1, (2, 8, 7, 5)), (k2, (4, 6, 1, 3))):
        for end, pin in zip((relay.coil.A2, relay.coil.A1, relay.co_1[14], relay.co_1[11]), pins, strict=True):
            fr.series(end, big.x1[pin], wire=WIRE)
    fr.series(outlet.x1[1], breaker.main[1], wire=WIRE)
    fr.series(outlet.x1[2], breaker.main[3], wire=WIRE)
    fr.series(breaker.main[2], small.x1[1], wire=WIRE)
    return _Port(plug)


@fr.unit("demo-outer", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")
def _outer(u: fr.Design) -> _Port:
    plug = u.add(_stack, "U1").X
    fr.mate(plug, u.add(_board, "M12345678901234").X)
    return _Port(plug)


@fr.unit("demo-top", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")
def _top(u: fr.Design) -> _Port:
    return _Port(u.add(_outer, "PART123456789012").X)


def test_long_mate_flags_under_a_box_take_one_level_of_page_height() -> None:
    design = fr.design("demo_parts")
    result = fr.build(design, unit_document(design.add(_top, "R")))
    assert [f.code for f in result.findings if f.severity is fr.Severity.ERROR] == []
    assert "WIRE_OVER_REFERENCE" not in {f.code for f in result.findings}  # R7140
