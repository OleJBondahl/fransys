"""Field case: a board's connector pins reach a far unit's loop through cabinet strips, with no mate between the units.
The bug: a wire spelled its net by its drawn piece and a marker by the whole net, so a marker at a wire end could miss its wire.
Fixed by WIRE-NET-NAME: a drawn wire spells its net with `net_text`, as the marker does (R5590, R5592)."""

from typing import Any, NamedTuple

import fransys as fr
from _drawn_pages import drawn_pages, markers_in
from _model_build_cover import unit_document


class _Board(NamedTuple):
    P1: Any
    P2: Any


class _Ends(NamedTuple):
    X1: Any
    X2: Any


class _Nothing(NamedTuple):
    pass


def _wire(*pairs: tuple[Any, Any]) -> None:
    for a, b in pairs:
        fr.series(a, b, wire=("BK", 0.75))


def _ends(u: fr.Design, relay: str) -> _Ends:
    """Two interface connectors; X2 drives the coil of `relay`."""
    x1 = u.device("X1", "DEMO-CONN-2P", interface=True)
    x2 = u.device("X2", "DEMO-CONN-2P", interface=True)
    k = u.device(relay, "DEMO-RLY-2CO-24")
    _wire((x2.x1[1], k.coil.A1), (x2.x1[2], k.coil.A2))
    return _Ends(x1, x2)


@fr.unit("demo-marker-board", revision=1, interface_version=1, date="2026-01-01", text="x", by="AB")
def _board(u: fr.Design) -> _Board:
    p2 = u.device("P2", "DEMO-CONN-2P", interface=True)
    p1 = u.device("P1", "DEMO-CONN-2P", interface=True)
    kb = u.device("KB", "DEMO-RLY-2CO-24")
    _wire((p2.x1[1], kb.coil.A2), (p2.x1[2], kb.coil.A1), (p2.x1[2], p1.x1[2]))
    return _Board(p1, p2)


@fr.unit("demo-marker-cabinet", revision=1, interface_version=1, date="2026-01-01", text="x", by="AB")
def _cabinet(u: fr.Design) -> _Ends:
    ends = _ends(u, "K1")
    b1 = u.add(_board, "B1")
    g1 = u.device("G1", "DEMO-PSU-24")
    ts1 = u.terminal_strip("TS1", "DEMO-TB-2.5", 1)
    ts2 = u.terminal_strip("TS2", "DEMO-TB-2.5", 1)
    ts3 = u.terminal_strip("TS3", "DEMO-TB-2.5", 2)
    _wire((b1.P2.x1[2], ts1[1].inner), (ts1[1].outer, ends.X1.x1[1]), (b1.P2.x1[1], ts2[1].inner), (ts2[1].outer, ends.X1.x1[2]))
    _wire((getattr(g1.output, "+"), ts3[1].outer), (getattr(g1.output, "-"), ts3[2].outer), (ts3[1].inner, b1.P1.x1[1]), (ts3[2].inner, b1.P1.x1[2]))
    u.dc_supply("S", g1)
    return ends


@fr.unit("demo-marker-far", revision=1, interface_version=1, date="2026-01-01", text="x", by="AB")
def _far(u: fr.Design) -> _Ends:
    ends = _ends(u, "K9")
    _wire((ends.X1.x1[1], ends.X1.x1[2]))
    return ends


@fr.unit("demo-marker-system", revision=1, interface_version=1, date="2026-01-01", text="x", by="AB")
def _system(u: fr.Design) -> _Nothing:
    cabinet, far = u.add(_cabinet, "A1"), u.add(_far, "A2")
    _wire(*((getattr(far, name).x1[int(pin)], getattr(cabinet, name).x1[int(pin)]) for name in ("X1", "X2") for pin in ("1", "2")))
    return _Nothing()


def test_each_marker_at_a_wire_end_carries_that_wires_net() -> None:
    """Over every drawn page, a link marker standing on a wire's end names the net that wire draws."""
    d = fr.design("demo_parts")
    d.add(_system, "S1")
    drawings = drawn_pages(fr.build(d, unit_document("demo-marker-system")).model).values()
    pairs = [(m.net, w.net) for page in drawings for m in markers_in(page) for w in page.wires if (m.x, m.y) in {w.points[0], w.points[-1]}]
    assert pairs
    assert [p for p in pairs if p[0] != p[1]] == []
