"""Field case: `fr.readability` of a container unit that titles its nested cabinet's pages.
The bug: fr.readability raised KeyError on a layout.page id, as leads were kept for pages the document does not print.
Fixed by layout-0260, the report holds each page once, by the run that drew it, and only a printed page has leads."""

from typing import Any, NamedTuple

import fransys as fr
import pytest
from _field_designs import fc_unit
from _model_build_cover import unit_document
from fransys.colours import BU

WIRE = (BU, 0.5)


class _Out(NamedTuple):
    pass


@fc_unit("demo-cabinet", title="Cabinet")
def _cabinet(u: Any) -> _Out:
    u.layout.profile(hide_unused_pins=True)
    with u.group("B", "Group"):
        psu = u.device("T1", "DEMO-PSU-24")
        lamps = [u.device(f"P{i}", "DEMO-LAMP-24") for i in range(5)]
        inputs = [u.device(f"D{i}", "DEMO-PLC-DI-2") for i in range(5)]
    u.ac_supply("MAINS", 230, psu.input.L, n=psu.input.N)
    u.dc_supply("S", psu)
    plus = u.terminal_strip("XP", "DEMO-TB-2.5-TWIN", 11, bridged=True)
    minus = u.terminal_strip("XN", "DEMO-TB-2.5-TWIN", 6, bridged=True)
    fr.series(getattr(psu.output, "+"), plus[1].inner, wire=WIRE)
    fr.series(getattr(psu.output, "-"), minus[1].inner, wire=WIRE)
    for n, (lamp, di) in enumerate(zip(lamps, inputs, strict=True)):
        fr.series(plus[2 + 2 * n].inner, lamp.lamp[1], wire=WIRE)
        fr.series(plus[3 + 2 * n].inner, di.di_1[1], wire=WIRE)
        fr.series(minus[2 + n].inner, lamp.lamp[2], wire=WIRE)
    return _Out()


@fc_unit("demo-container", title="Container")
def _container(u: Any) -> _Out:
    u.add(_cabinet, "U1")
    with u.group("A", "Own"):
        psu = u.device("T1", "DEMO-PSU-24")
        lamp = u.device("H1", "DEMO-LAMP-24")
    u.ac_supply("MAINS", 230, psu.input.L, n=psu.input.N)
    fr.series(getattr(psu.output, "+"), lamp.lamp[1], wire=WIRE)
    fr.series(getattr(psu.output, "-"), lamp.lamp[2], wire=WIRE)
    return _Out()


@pytest.fixture(scope="module")
def built() -> fr.BuildResult:
    d = fr.design("demo_parts")
    d.add(_container, "C1")
    return fr.build(d, unit_document("demo-container"))


def test_readability_reports_a_container_titling_its_nested_cabinet(built: fr.BuildResult) -> None:
    report = fr.readability(built)
    assert report.pages
