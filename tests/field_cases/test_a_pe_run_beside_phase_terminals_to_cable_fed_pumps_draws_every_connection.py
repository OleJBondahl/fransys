"""Field case: a cabinet's incoming L1-L3, N and PE feed a lamp (L1 to N) and two cable-fed pumps by a bridged run per phase and one for PE.
A phase terminal stands beside PE terminals on X1 (the shape of KI-1637, closed: the real shape draws every connection at salts - and a-e, R4908)."""

from collections import Counter
from itertools import product
from typing import Any, NamedTuple

import fransys as fr
import pytest
from _drawn_pages import drawn_pages, markers_in, ref_texts
from _factory import salted
from _field_designs import assert_every_connection_drawn, fc_design
from _model_build_cover import unit_document
from fransys.colours import BK, BN, BU, GNYE, GY

from fransys_model.layout import DrawingSet, Page, layout_of


class _Io(NamedTuple):
    LS: tuple[fr.Run, ...]
    N: fr.Run
    PE: fr.Run
    OUT: tuple[fr.Run, ...]
    PE_OUT: fr.Run


SALTS = ("-", "a", "b", "c", "d", "e")
_PHASES = (("U", BN), ("V", BK), ("W", GY))


def _cabinet(*, rail: bool) -> Any:
    @fr.unit("demo-cab", revision=1, interface_version=1, date="2026-10-14", text="first", by="AB")
    def cab(u: fr.Design) -> _Io:
        with u.group("SUP", "Supply"):
            x1 = u.terminal_strip("X1", "DEMO-TB-2.5", pe="DEMO-TB-PE-2.5", interface=True)
            ls = tuple(x1.run(f"L{k}", 1) for k in range(1, 4))
            pe1 = x1.run("PE", 1, rail=fr.PE)
            lamp, n1 = u.device("H1", "DEMO-LAMP-24"), x1.run("N", 1)
            fr.series(ls[0][1].inner, lamp.lamp[1], wire=(BN, 0.5))
            fr.series(lamp.lamp[2], n1[1].inner, wire=(BU, 0.5))
        x3 = u.terminal_strip("X3", "DEMO-TB-2.5", pe="DEMO-TB-PE-2.5", interface=True)
        out = tuple(x3.run(f"L{k}", 2, bridged=True) for k in range(1, 4))
        for run, feed in zip(out, ls, strict=True):
            fr.series(feed[1].inner, run[1].inner, wire=(BK, 2.5))
        pe3 = x3.run("PE", 2, bridged=True, rail=fr.PE if rail else None)
        fr.series(pe1[1].inner, pe3[1].inner, wire=(GNYE, 2.5))
        fr.earth(pe1[1])
        return _Io(ls, n1, pe1, out, pe3)

    return cab


def _build(salt: str, *, rail: bool) -> fr.BuildResult:
    with salted(salt):
        return _design(rail=rail)


def _design(*, rail: bool) -> fr.BuildResult:
    d = fc_design("PE", location="CAB")
    cabinet = d.location("CAB", "Cabinet")
    cab = d.add(_cabinet(rail=rail), "U1", location=None)
    with d.group("IN", "Incoming"):
        x0 = d.terminal_strip("X2", "DEMO-TB-2.5", pe="DEMO-TB-PE-2.5", external=True)
        for k, run in enumerate(cab.LS, 1):
            fr.series(x0.run(f"L{k}", 1)[1].inner, run[1].outer, wire=(BK, 2.5))
        fr.series(x0.run("N", 1)[1].inner, cab.N[1].outer, wire=(BU, 0.5))
        fr.series(x0.run("PE", 1)[1].inner, cab.PE[1].outer, wire=(GNYE, 2.5))
    for n in (1, 2):
        with d.group(f"P{n}", f"Pump {n}"):
            motor = d.device(f"M{n}", "DEMO-MOTOR-4KW")
            cable = d.cable(f"W{n}", "DEMO-CBL-4G1.5")
            for (pin, colour), run in zip(_PHASES, cab.OUT, strict=True):
                cable.core(colour, run[n].outer, getattr(motor.motor, pin))
            cable.core(GNYE, cab.PE_OUT[n].outer, motor.motor.PE)
    return fr.build(d, unit_document(cabinet), unit_document(cab))


@pytest.fixture(scope="module", params=list(product(SALTS, (False, True))), ids=lambda p: f"{p[0]}-{'flagged-pe-rail' if p[1] else 'pe-strip'}")
def built(request: pytest.FixtureRequest) -> fr.BuildResult:
    """The cabinet's X3 feeds two pumps by cable, its PE terminals plain and then a declared rail (POWER), at every salt."""
    salt, rail = request.param
    return _build(salt, rail=rail)


def test_the_pe_run_beside_the_phase_terminals_draws_every_connection(built: fr.BuildResult) -> None:
    """Every conductor of the supply, the lamp and the two pump cables is drawn; no ERROR, no refusal, no unread ink."""
    assert len(drawn_pages(built.model)) >= 2
    assert_every_connection_drawn(built)
    codes = Counter(f.code for f in fr.check(built))
    assert [code for code in codes if code in {"DRAWING_SET_REFUSED", "NO_CELL"}] == []
    assert [f.code for f in built.findings if f.severity.name == "ERROR"] == []


def test_the_parent_page_names_no_pin_inside_the_unit(built: fr.BuildResult) -> None:
    """R1542: a unit's inner wire stays off the parent page, so no stub there names its lamp -U1-H1 (R6293)."""
    pages, sets = layout_of(built.model, Page), layout_of(built.model, DrawingSet)
    parent = [d for pid, d in drawn_pages(built.model).items() if sets[pages[pid].drawing_set].unit is None]
    assert [t for d in parent for m in markers_in(d) for t in ref_texts(m) if "-U1-H1:" in t] == []
