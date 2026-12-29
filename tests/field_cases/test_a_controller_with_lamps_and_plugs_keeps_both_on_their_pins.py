"""Field case: one controller connector carries two lamps between its own pins and two cable plugs.
The bug: the plugs stood beside the controller and their wires were cut to link markers (BOX-BY-ITS-PINS)."""

import fransys as fr
import pytest
from _box_stand_case import WIRE, on_pins


def _fill(d: fr.Design) -> None:
    with d.group("G1", "Controller"):
        k = d.device("KE1", "DEMO-CTRL-26")
    with d.group("G2", "Lamps"):
        for i in range(2):
            h = d.device(f"H{i + 1}", "DEMO-LAMP-24")
            fr.series(getattr(k.out, f"OUT{2 * i + 1:02d}"), h.lamp, getattr(k.out, f"OUT{2 * i + 2:02d}"), wire=WIRE)
    with d.group("G3", "Plugs"):
        plugs = [d.device(f"J{n}", "DEMO-PLUG-8") for n in (1, 2)]
    for i in range(16):
        fr.series(getattr(k.out, f"OUT{i + 5:02d}"), plugs[i // 8].x1[i % 8 + 1], wire=WIRE)
    d.unused(*[getattr(k.out, f"OUT{n:02d}") for n in range(21, 27)])


@pytest.mark.rule("BOX-BY-ITS-PINS")
def test_the_plugs_stand_on_their_pins_beside_the_lamps() -> None:
    on_pins(_fill, 18, bends=2)  # each lamp's return runs back to its own pin
