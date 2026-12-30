"""Field case: two sibling units' connectors are mated; each side joins pins 1 and 2 and wires them to its own relay.

Both stand on one page, so the cut counted each mate as a drawn wire; no wire joins two nets, so R7448 gives each pin a reference."""

from typing import NamedTuple

import fransys as fr
from _model_build_cover import unit_document
from fransys.colours import BU


class _One(NamedTuple):
    C: fr.Device


def _unit(name: str, body) -> fr.UnitDef[_One]:
    return fr.unit(f"demo-wired-mate-{name}", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")(body)


def _plug(u: fr.Design) -> _One:
    return _One(u.device("X1", "DEMO-HSG-4F", interface=True))


def _header(u: fr.Design) -> _One:
    return _One(u.device("J1", "DEMO-CONN-4P", interface=True))


def _cab(u: fr.Design) -> _One:
    plug = u.add(_unit("plug", _plug), "A1").C
    header = u.add(_unit("header", _header), "A2").C
    fr.mate(plug, header)
    for n, side in enumerate((plug, header), 1):
        fr.series(side.x1[1], side.x1[2], wire=(BU, 0.5))
        relay = u.device(f"K{n}", "DEMO-RLY-2CO-24")
        u.unused(relay.co_1, relay.co_2)
        fr.series(side.x1[2], relay.coil, wire=(BU, 0.5))
    return _One(plug)


def test_a_mate_whose_two_sides_are_both_wired_is_named() -> None:
    design = fr.design("demo_parts")
    cab = design.add(_unit("cab", _cab), "C1")
    result = fr.build(design, unit_document(cab))
    assert [f.code for f in result.findings if f.severity is fr.Severity.ERROR] == []
