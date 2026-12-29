"""Field case: per-phase rows and bridged runs stand as written after a three-pole breaker.
A bridged run that takes every pole is drawn as written, its bridge in the terminal table (R6725); one tap per phase keeps them apart."""

import fransys as fr
from _field_designs import assert_every_connection_drawn, bridged_feeder
from _model_build_cover import cabinet_document
from fransys.colours import BK


def test_bridged_runs_across_three_poles_build_and_draw_as_written() -> None:
    d, ac, q0, x1 = bridged_feeder()
    runs = [x1.run(phase, bridged=True) for phase in ("L1", "L2", "L3")]
    fr.series(ac, q0.element, fr.parallel(*runs), wire=(BK, 2.5))
    result = fr.build(d, cabinet_document(d.location("C1", "Cabinet")))
    assert_every_connection_drawn(result)
    assert [f for f in fr.check(result) if f.severity is not fr.Severity.INFO] == []


def test_one_bridged_run_per_phase_wired_pole_by_pole_builds() -> None:
    d, ac, q0, x1 = bridged_feeder()
    fr.series(ac, q0.element, wire=(BK, 2.5))
    for pin, phase in (("2", "L1"), ("4", "L2"), ("6", "L3")):
        fr.series(getattr(q0.element, pin), x1.run(phase, 3, bridged=True)[1], wire=(BK, 2.5))
    result = fr.build(d, cabinet_document(d.location("C1", "Cabinet")))
    assert_every_connection_drawn(result)
    assert [f for f in fr.check(result) if f.severity is not fr.Severity.INFO] == []


def test_two_plain_runs_in_a_parallel_build_with_no_error() -> None:
    d, ac, q0, x1 = bridged_feeder()
    fr.series(ac, q0.element, fr.parallel(x1.run("A", 3), x1.run("B", 3)), wire=(BK, 2.5))
    result = fr.build(d, cabinet_document(d.location("C1", "Cabinet")))
    assert_every_connection_drawn(result)
    assert [f.code for f in result.findings if f.severity is fr.Severity.ERROR] == []


def test_a_tuple_of_taps_one_per_phase_builds() -> None:
    d, ac, q0, x1 = bridged_feeder()
    taps = tuple(x1.run(phase, 3, bridged=True)[1] for phase in ("L1", "L2", "L3"))
    fr.series(ac, q0.element, taps, wire=(BK, 2.5))
    result = fr.build(d, cabinet_document(d.location("C1", "Cabinet")))
    assert_every_connection_drawn(result)
    assert [f for f in fr.check(result) if f.severity is not fr.Severity.INFO] == []
