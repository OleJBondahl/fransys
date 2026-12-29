"""Field case: one cable plug is wired pin for pin to one controller connector.
The bug: the single plug was stacked as a box under the controller and seven of its eight wires bent (BOX-BY-ITS-PINS)."""

import fransys as fr
import pytest
from _box_stand_case import WIRE, on_pins


def _fill(d: fr.Design) -> None:
    with d.group("G1", "Controller"):
        k = d.device("KE1", "DEMO-CTRL-26")
    with d.group("G2", "Plugs"):
        plug = d.device("J1", "DEMO-PLUG-8")
    for i in range(8):
        fr.series(getattr(k.out, f"OUT{i + 1:02d}"), plug.x1[i + 1], wire=WIRE)
    d.unused(*[getattr(k.out, f"OUT{n:02d}") for n in range(9, 27)])


@pytest.mark.rule("BOX-BY-ITS-PINS")
def test_one_plug_stands_over_its_pins_with_every_wire_one_vertical_segment() -> None:
    on_pins(_fill, 8)
