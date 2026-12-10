"""Field case: a 3-pole contactor in one cabinet's document cabled, with its PE core, to a motor in another's.
The bug (KI-496, closed): the bundle's one marker listed its far ports, but the checker credited no other lane's end, so
CONNECTION_NOT_DRAWN and DANGLING_WIRE_END showed. The lanes end at the one cut-end x; the checker joins them (R1351, R1352)."""

from collections import Counter
from contextlib import nullcontext

import fransys as fr
import pytest
from _drawn_pages import drawn_pages, markers_in
from _field_designs import assert_every_connection_drawn, fc_design
from _model_build_cover import unit_document
from fransys.colours import BK, BN, GNYE, GY

from fransys_model.kernel import id_namespace

SALTS = ("-", "a", "b", "c", "d", "e")
_PHASES = ((2, "U", BN), (4, "V", BK), (6, "W", GY))


def _built(salt: str) -> fr.BuildResult:
    with id_namespace(salt) if salt != "-" else nullcontext():
        return _design()


def _design() -> fr.BuildResult:
    d = fc_design("Drive", location="CAB", number="D-1", customer="Demo Co", author="XX", date="2026-10-29")
    cab, fld = d.location("CAB", "Cabinet"), d.location("FLD", "Field")
    pe = d.terminal_strip("X1", "DEMO-TB-2.5", pe="DEMO-TB-PE-2.5").run("PE", 2)
    for n in (1, 2):
        k, m = d.device(f"K{n}", "DEMO-CTR-3P-NC"), d.device(f"M{n}", "DEMO-MOTOR-4KW", location=fld)
        cable = d.cable(f"W{n}", "DEMO-CBL-4G1.5")
        for p, q, colour in _PHASES:
            cable.core(colour, k.main[p], m.motor[q])
        cable.core(GNYE, pe[n], m.motor.PE)
    return fr.build(d, unit_document(cab), unit_document(fld))


@pytest.fixture(scope="module", params=SALTS)
def built(request: pytest.FixtureRequest) -> fr.BuildResult:
    return _built(request.param)


def test_every_conductor_between_the_two_documents_has_a_marker_at_both_ends(built: fr.BuildResult) -> None:
    assert_every_connection_drawn(built)
    assert Counter(f.code for f in fr.check(built))["DANGLING_WIRE_END"] == 0


# per cable: the phase bundle and the PE core, each one marker at both ends of its cut (2 cables, 8).
def test_every_bundle_draws_one_marker_per_cut(built: fr.BuildResult) -> None:
    assert sum(len(markers_in(drawing)) for drawing in drawn_pages(built.model).values()) == 8
