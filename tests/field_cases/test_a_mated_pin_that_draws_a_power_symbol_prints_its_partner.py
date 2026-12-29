"""Field case: a mated pin that draws a power symbol prints its mate partner, and only its partner, at its mating port (GROUND-NET-LOST).
Before, no stub was planned (CONNECTION_NOT_ACCOUNTED), or one box named the far end of the pin's wire as if the plug mated with it."""

from typing import NamedTuple

import fransys as fr
import pytest
from _model_build_cover import unit_document
from fransys.colours import BU

from fransys_model.derive import mate_pairs
from fransys_model.layout import LinkMarker, layout_of

FILLERS = 60


class _One(NamedTuple):
    X: fr.Device


@fr.unit("demo-mated-power-board", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")
def _board(u: fr.Design) -> _One:
    header = u.device("J1", "DEMO-HSG-4M", interface=True)
    fr.series(header.x1[2], header.x1[3], wire=fr.BUSBAR)
    return _One(header)


def _supply(u: fr.Design, plug: fr.Device) -> None:
    supply = u.dc_supply("24VDC", u.device("G1", "DEMO-PSU-24"))
    fr.series(supply.plus, plug.x1[1], wire=(BU, 0.5))
    fr.series(supply.minus, plug.x1[2], wire=(BU, 0.5))


def _strips(u: fr.Design, plug: fr.Device) -> None:
    supply = u.dc_supply("24VDC", u.device("G1", "DEMO-PSU-24"), names=("24V", "GND"))
    for tag, end, pin in (("X1", supply.plus, "1"), ("X2", supply.minus, "2")):
        strip = u.terminal_strip(tag, "DEMO-TB-2.5", 2).run(tag, 2, bridged=True)
        fr.series(end, strip[1], wire=(BU, 0.5))
        fr.series(strip[2].outer, plug.x1[int(pin)], wire=(BU, 0.5))


def _box(feed) -> fr.UnitDef[_One]:
    def box(u: fr.Design) -> _One:
        with u.group("G3", "Filler"):
            for n in range(FILLERS):
                coil, lamp = u.device(f"K{n}", "DEMO-RLY-2CO-24"), u.device(f"H{n}", "DEMO-LAMP-24")
                fr.series(coil.coil.A1, lamp.lamp, u.terminal_strip(f"X{n + 10}", "DEMO-TB-2.5", 1)[1], wire=(BU, 0.5))
        with u.group("G2", "Plug"):
            plug = u.device("X9", "DEMO-HSG-4F")
        fr.mate(plug, u.add(_board, "U1").X)
        with u.group("G1", "Supply"):
            feed(u, plug)
        return _One(plug)

    return fr.unit(f"demo-mated-power-box{feed.__name__}", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")(box)


@pytest.mark.rule("JOINTS")
@pytest.mark.parametrize("feed", [_supply, _strips])
def test_a_mated_supply_pin_names_only_its_partner_on_the_mating_side(feed) -> None:
    d = fr.design("demo_parts")
    result = fr.build(d, unit_document(d.add(_box(feed), "JB")))
    assert [f.message for f in result.findings if f.severity is fr.Severity.ERROR] == []
    mates = {(a, b) for _, x, y in mate_pairs(result.model) for a, b in ((x, y), (y, x))}
    boxes = [{(p.port, p.far) in mates for p in m.pairs} for m in layout_of(result.model, LinkMarker).values() if m.pairs]
    assert {True} in boxes
    assert {True, False} not in boxes
