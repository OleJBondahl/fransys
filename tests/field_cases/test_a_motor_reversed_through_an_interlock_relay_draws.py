"""Field case: a motor is reversed by two changeover relays, one fed through an interlock relay's break contacts.
The bug: a column held rigid was also ordered apart, so the set drew nothing (PLACEMENT_PROBLEM); fixed by R6649 (`_binds_itself`)."""

import fransys as fr
from _field_designs import fc_design
from _model_build_cover import cabinet_document
from fransys.colours import BK

from fransys_model.derive import wire_rows


def test_every_wire_of_the_interlocked_reversing_pair_is_drawn() -> None:
    d = fc_design("Interlocked reverser", location="CAB")
    x = d.terminal_strip("X1", "DEMO-TB-2.5")
    plus, minus = x.run("24V", bridged=True), x.run("GND", bridged=True)
    psu = d.device("T1", "DEMO-PSU-24")
    d.ac_supply("MAINS", 230, psu.input.L, n=psu.input.N)
    d.dc_supply("S", psu)
    fr.series(getattr(psu.output, "+"), plus, wire=(BK, 1.5))
    fr.series(getattr(psu.output, "-"), minus, wire=(BK, 1.5))
    motor = d.device("M1", "DEMO-ACT-4P-2SW")
    interlock = d.device("KA1", "DEMO-RLY-2CO-24")
    forward = d.device("K2", "DEMO-RLY-2CO-24").co_1
    reverse = d.device("K1", "DEMO-RLY-2CO-24").co_1
    fr.series(plus, getattr(interlock.co_1, "12"), wire=(BK, 1.5))
    fr.series(getattr(interlock.co_1, "11"), getattr(forward, "12"), wire=(BK, 1.5))
    fr.series(minus, getattr(interlock.co_2, "22"), wire=(BK, 1.5))
    fr.series(getattr(interlock.co_2, "21"), getattr(forward, "14"), wire=(BK, 1.5))
    fr.series(getattr(forward, "11"), motor.power[1], wire=(BK, 1.5))
    fr.series(plus, getattr(reverse, "12"), wire=(BK, 1.5))
    fr.series(minus, getattr(reverse, "14"), wire=(BK, 1.5))
    fr.series(getattr(reverse, "11"), motor.power[2], wire=(BK, 1.5))

    result = fr.build(d, cabinet_document(d.location("CAB", "Cabinet")))

    codes = {f.code for f in fr.check(result)}
    assert not codes & {"PLACEMENT_PROBLEM", "DRAWN_READ_INCOMPLETE", "CONNECTION_NOT_DRAWN"}, codes
    assert len(wire_rows(result.model)) == 10
