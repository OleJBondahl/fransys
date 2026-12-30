"""Field case: a button feeds loads in parallel, one body taller than the others (a relay coil beside lamps).
The bug: the supply's return ran one step under a lamp pin, through the coil and its pin text (designer R7501)."""

import fransys as fr
import pytest
from _box_stand_case import WIRE, on_pins


@pytest.mark.rule("WIRE-NEVER-THROUGH-BODY")
@pytest.mark.parametrize("branches", ["KH", "HK", "KHH", "HKH", "HHK"])  # K the coil, H a lamp
def test_the_return_of_a_parallel_passes_no_body_and_is_drawn_as_wire(branches: str) -> None:
    def fill(d: fr.Design) -> None:
        g1, s1 = d.device("G1", "DEMO-PSU-24"), d.device("S1", "DEMO-PB-NO")
        loads = [
            d.device(f"K{n}", "DEMO-RLY-2CO-24").coil if kind == "K" else d.device(f"H{n}", "DEMO-LAMP-24").lamp for n, kind in enumerate(branches)
        ]
        fr.series(getattr(g1.output, "+"), s1.sw, fr.parallel(*loads), getattr(g1.output, "-"), wire=WIRE)

    on_pins(fill, 2 * len(branches) + 1, bends=2 * len(branches) + 1)  # no OVERLAP, no link marker
