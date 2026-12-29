"""Field case: a coil fed through a break contact is written before a two-pole changeover relay that reverses a motor on the same runs.
The bug: a box held to a lane behind its column's own trunk, so the set drew nothing (PLACEMENT_PROBLEM); fixed by R6649 (`_holding_lanes`)."""

import fransys as fr
from _field_designs import fc_design
from _model_build_cover import cabinet_document
from fransys.colours import BK

from fransys_model.derive import wire_rows


def test_every_wire_of_the_coil_circuit_and_the_two_pole_reverser_is_drawn() -> None:
    d = fc_design("Two-pole reverser", location="CAB")
    x = d.terminal_strip("X1", "DEMO-TB-2.5")
    plus, minus = x.run("24V", bridged=True), x.run("GND", bridged=True)
    motor = d.device("M1", "DEMO-ACT-4P-2SW")
    coil = d.device("Q1", "DEMO-RLY-2CO-24").coil
    stop = d.device("KA1", "DEMO-RLY-2CO-24").co_1
    fr.series(plus, getattr(stop, "11"), wire=(BK, 0.75))
    fr.series(getattr(stop, "12"), coil.A1, wire=(BK, 0.75))
    fr.series(coil.A2, minus, wire=(BK, 0.75))
    reverser = d.device("KA8", "DEMO-RLY-2CO-24")
    fr.series(minus, getattr(reverser.co_1, "14"), wire=(BK, 1.5))
    fr.series(plus, getattr(reverser.co_1, "12"), wire=(BK, 1.5))
    fr.series(getattr(reverser.co_1, "11"), motor.power[2], wire=(BK, 1.5))
    fr.series(minus, getattr(reverser.co_2, "22"), wire=(BK, 1.5))
    fr.series(plus, getattr(reverser.co_2, "24"), wire=(BK, 1.5))
    fr.series(getattr(reverser.co_2, "21"), motor.power[1], wire=(BK, 1.5))

    result = fr.build(d, cabinet_document(d.location("CAB", "Cabinet")))

    codes = {f.code for f in fr.check(result)}
    assert not codes & {"PLACEMENT_PROBLEM", "DRAWN_READ_INCOMPLETE", "CONNECTION_NOT_DRAWN"}, codes
    assert len(wire_rows(result.model)) == 9
