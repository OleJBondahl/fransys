"""Field case: a terminal whose two faces go to two external-device box pins, on a supply that crosses three units.
The bug: the second face's net overwrote the first's side, so the page was refused with PLACEMENT_PROBLEM. Fixed by R6422."""

from typing import Any, NamedTuple

import fransys as fr
from _field_designs import assert_every_connection_drawn
from _model_build_cover import unit_document


class _Io(NamedTuple):
    a: Any
    b: Any = None


@fr.unit("face-sup", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB", title="Supply", number="F-1")
def _supply(u: Any) -> _Io:
    x = u.device("X1", "DEMO-CONN-2P", interface=True)
    psu = u.device("T1", "DEMO-PSU-24")
    u.ac_supply("MAINS", 230, psu.input.L, n=psu.input.N)
    dc = u.dc_supply("S", psu)
    fr.series(dc.plus, x.x1[1], wire=0.5)
    fr.series(dc.minus, x.x1[2], wire=0.5)
    return _Io(x)


@fr.unit("face-box", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB", title="Box", number="F-2")
def _box(u: Any) -> _Io:
    a1, a2 = (u.device(tag, None, external=True, interface=True, terminals=("P",)) for tag in ("A1", "A2"))
    strip = u.terminal_strip("XT", "DEMO-TB-2.5", 1)
    fr.series(a1.P, strip[1].inner, wire=0.5)
    fr.series(strip[1].outer, a2.P, wire=0.5)
    return _Io(a1, a2)


@fr.unit("face-load", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB", title="Load", number="F-3")
def _load(u: Any) -> _Io:
    x = u.device("X1", "DEMO-CONN-2P", interface=True)
    coil = u.device("K1", "DEMO-CTR-3P-24").coil
    fr.series(x.x1[1], coil.A1, wire=0.5)
    fr.series(x.x1[2], coil.A2, wire=0.5)
    return _Io(x)


def test_every_conductor_is_drawn() -> None:
    d = fr.design("demo_parts", location="PLANT")
    d.location("PLANT", "Plant room")
    sup, box, load = (d.add(u, name, location=None) for u, name in ((_supply, "U1"), (_box, "U2"), (_load, "U3")))
    fr.series(sup.a.x1[1], box.a.P, wire=0.5)
    fr.series(box.b.P, load.a.x1[1], wire=0.5)
    fr.series(sup.a.x1[2], load.a.x1[2], wire=0.5)
    assert_every_connection_drawn(fr.build(d, *(unit_document(f"face-{n}") for n in ("sup", "box", "load"))))
