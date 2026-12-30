"""Field case: a series with a parallel group on either side of a cable wires every member.
The bug: only the first listed member took the cable's side, the others' pins stayed open (R6915)."""

import fransys as fr
import pytest
from fransys.colours import BK

from fransys_model import derive


@pytest.mark.parametrize("order", [(1, 2, 3), (3, 1, 2)])
def test_every_pin_of_both_groups_has_a_wire(order: tuple[int, int, int]) -> None:
    d = fr.design("demo_parts")
    x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 2)
    f = [d.device(f"F{n}", "DEMO-MCB-C6").element for n in order]
    h = [d.device(f"H{n}", "DEMO-LAMP-24").lamp for n in order]
    cable = d.cable("W1", "DEMO-CBL-3X0.34")
    fr.series(x1[1], fr.parallel(*f), cable, fr.parallel(*h), x1[2], wire=(BK, 0.5))
    rows = derive.wire_rows(fr.build(d).model)
    ends = {end.split(":")[0] + ":" + end.split(":")[1] for row in rows for end in (row.from_, row.to)}
    members = {pin for tag in ("F", "H") for n in order for pin in (f"-{tag}{n}:1", f"-{tag}{n}:2")}
    assert members <= ends
