"""Field case: three cable plugs are each wired pin for pin to one controller connector.
The bug: each plug stood beside the controller, the wires looped round and most were cut to link markers (BOX-BY-ITS-PINS)."""

import fransys as fr
import pytest
from _box_stand_case import WIRE, on_pins


def _fill(d: fr.Design) -> None:
    with d.group("G1", "Controller"):
        k = d.device("KE1", "DEMO-CTRL-26")
    with d.group("G2", "Plugs"):
        plugs = [d.device(f"J{n}", "DEMO-PLUG-8") for n in (1, 2, 3)]
    for i in range(24):
        fr.series(getattr(k.out, f"OUT{i + 1:02d}"), plugs[i // 8].x1[i % 8 + 1], wire=WIRE)
    d.unused(k.out.OUT25, k.out.OUT26)


@pytest.mark.rule("BOX-BY-ITS-PINS")
def test_three_plugs_stand_over_their_pins_with_straight_wires_and_no_marker() -> None:
    on_pins(_fill, 24)
