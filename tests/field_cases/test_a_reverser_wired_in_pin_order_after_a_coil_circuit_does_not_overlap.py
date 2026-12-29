"""Field case: a coil fed through a break contact is written before a two-pole changeover relay, wired in pin order, that reverses a motor.
The bug (KI-1739, R7082): a reference arrow and its link text print on a generic box, OVERLAP 2."""

import fransys as fr
from _field_designs import fc_design
from _model_build_cover import cabinet_document
from fransys.colours import BK


def test_the_two_pole_reverser_wired_in_pin_order_prints_over_nothing() -> None:
    d = fc_design("Two-pole reverser", location="CAB")
    x = d.terminal_strip("X1", "DEMO-TB-2.5")
    plus, minus = x.run("24V", bridged=True), x.run("GND", bridged=True)
    motor = d.device("M1", "DEMO-ACT-4P-2SW")
    coil, stop = d.device("Q1", "DEMO-RLY-2CO-24").coil, d.device("KA1", "DEMO-RLY-2CO-24").co_1
    for a, b in ((plus, getattr(stop, "11")), (getattr(stop, "12"), coil.A1), (coil.A2, minus)):
        fr.series(a, b, wire=(BK, 0.75))
    reverser = d.device("KA8", "DEMO-RLY-2CO-24")
    for co, high, low, common, power in ((reverser.co_1, "12", "14", "11", 1), (reverser.co_2, "24", "22", "21", 2)):
        fr.series(plus, getattr(co, high), wire=(BK, 1.5))
        fr.series(minus, getattr(co, low), wire=(BK, 1.5))
        fr.series(getattr(co, common), motor.power[power], wire=(BK, 1.5))
    result = fr.build(d, cabinet_document(d.location("CAB", "Cabinet")))
    assert "OVERLAP" not in {f.code for f in fr.check(result)}
