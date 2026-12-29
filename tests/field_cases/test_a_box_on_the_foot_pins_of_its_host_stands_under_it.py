"""Field case: three two-pin cable plugs are wired to the foot pins of a box.
The bug: the plugs stood beside their host and the wires looped round to it (BOX-BY-ITS-PINS)."""

import fransys as fr
import pytest
from _box_stand_case import WIRE, on_pins


def _fill(d: fr.Design) -> None:
    with d.group("G1", "Detector"):
        g = d.device("B0", "DEMO-GAS-DETECTOR")
    with d.group("G2", "Plugs"):
        for i in range(3):
            j = d.device(f"J{i + 1}", "DEMO-CONN-2P")
            fr.series(g.signal[3 + 2 * i], j.x1[1], wire=WIRE)
            fr.series(j.x1[2], g.signal[4 + 2 * i], wire=WIRE)
    d.unused(g.signal[9], g.supply[1], g.supply[2])


@pytest.mark.rule("BOX-BY-ITS-PINS")
def test_the_plugs_stand_under_the_foot_pins_with_straight_wires() -> None:
    (_, top), *under = on_pins(_fill, 6)
    assert all(y > top for _, y in under), (top, under)
