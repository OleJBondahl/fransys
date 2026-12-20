"""Field case: three strip terminals feed the poles of a three-pole breaker, which feeds a motor of a narrower pitch.
The bug: the lanes took the motor's pitch, so two of the three terminal leads jogged into the breaker poles (KI-1141, G05-PIN-LINE).
Fixed by LANE-PITCH-POLES (R2666): the first symbol a lane holds, top to bottom, sets its pitch."""

import fransys as fr
from _drawn_pages import drawn_pages
from _field_designs import fc_design
from _model_build_cover import cabinet_document
from fransys.colours import BK


def test_each_terminal_lead_into_a_breaker_pole_is_straight() -> None:
    d = fc_design("Poles", location="CAB", date="2026-12-18")
    cab = d.location("CAB", "Cabinet")
    run = d.terminal_strip("X1", "DEMO-TB-2.5").run("L", 3)
    with d.group("G", "Group"):
        q1, m1 = d.device("Q1", "DEMO-MCB-3P"), d.device("M1", "DEMO-MOTOR-4KW")
    fr.series((run[1], run[2], run[3]), q1.element, m1.motor, wire=(BK, 1.5))
    (page,) = drawn_pages(fr.build(d, cabinet_document(cab)).model).values()
    xs = {n: {x for w in page.wires if w.net == n for x, _ in w.points} for n in {w.net for w in page.wires if "X1/terminal/L/" in w.net}}
    assert len(xs) == 3
    assert all(len(x) == 1 for x in xs.values()), xs
