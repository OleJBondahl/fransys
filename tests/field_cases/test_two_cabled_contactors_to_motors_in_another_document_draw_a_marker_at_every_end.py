"""Field case: a 3-pole contactor in one cabinet's document cabled, with its PE core, to a motor in another's.
The bug (KI-496, closed): the bundle's one marker listed its far ports, but the checker credited no other lane's end, so
CONNECTION_NOT_DRAWN and DANGLING_WIRE_END showed. The lanes end at the one cut-end x; the checker joins them (R1351, R1352)."""

from collections import Counter

import fransys as fr
import pytest
from _drawn_pages import drawn_pages, markers_in
from _factory import salted
from _field_designs import assert_every_connection_drawn, drawn_findings, fc_design
from _model_build_cover import unit_document
from fransys.colours import BK, BN, GNYE, GY

from fransys_model.layout import LinkMarker, layout_of

SALTS = ("-", "a", "b", "c", "d", "e")
_PHASES = ((2, "U", BN), (4, "V", BK), (6, "W", GY))


def _built(salt: str) -> fr.BuildResult:
    with salted(salt):
        return _design()


def _design() -> fr.BuildResult:
    d = fc_design("Drive", location="CAB", number="D-1", customer="Demo Co", author="XX", date="2026-10-29")
    cab, fld = d.location("CAB", "Cabinet"), d.location("FLD", "Field")
    pe = d.terminal_strip("X1", "DEMO-TB-2.5", pe="DEMO-TB-PE-2.5").run("PE", 2)
    for n in (1, 2):
        k, m = d.device(f"K{n}", "DEMO-CTR-3P-NC"), d.device(f"M{n}", "DEMO-MOTOR-4KW", location=fld)
        cable = d.cable(f"W{n}", "DEMO-CBL-4G1.5")
        for p, q, colour in _PHASES:
            cable.core(colour, k.main[p], getattr(m.motor, q))
        cable.core(GNYE, pe[n], m.motor.PE)
    return fr.build(d, unit_document(cab), unit_document(fld))


@pytest.fixture(scope="module", params=SALTS)
def built(request: pytest.FixtureRequest) -> fr.BuildResult:
    return _built(request.param)


def test_every_conductor_between_the_two_documents_has_a_marker_at_both_ends(built: fr.BuildResult) -> None:
    assert_every_connection_drawn(built)
    assert Counter(f.code for f in drawn_findings(built))["DANGLING_WIRE_END"] == 0


# LANE-OVER-REFERENCE (R7391): the cable's lanes pass above the stubbed PE pin of their own motor.
def test_no_lane_runs_over_the_reference_of_its_own_pin(built: fr.BuildResult) -> None:
    assert Counter(f.code for f in built.findings)["WIRE_OVER_REFERENCE"] == 0


# per cable: the phase bundle one marker at both ends of its cut, the PE core one in CAB, its terminal drawn beside the motor (2 cables, 6).
def test_every_bundle_draws_one_marker_per_cut(built: fr.BuildResult) -> None:
    assert sum(len(markers_in(drawing)) for drawing in drawn_pages(built.model).values()) == 6


def test_a_stub_for_three_poles_keeps_its_reach(built: fr.BuildResult) -> None:
    """R7214: the flag reaches the lanes of the poles it names, so a bundle's stub for all three still covers them."""
    stubs = [m for m in layout_of(built.model, LinkMarker).values() if len(m.pairs) == 3]
    assert sorted(m.height for m in stubs) == [48, 48, 72, 72]  # a far end's place line is reserved (ROOM-BY-MODEL)
    tips = {(m.x, m.y) for m in stubs}
    drawn = [s.outline for drawing in drawn_pages(built.model).values() for s in markers_in(drawing) if (s.x, s.y) in tips]
    assert [o.h for o in drawn if o] == [48] * 4  # drawn to the lanes, not to the room
