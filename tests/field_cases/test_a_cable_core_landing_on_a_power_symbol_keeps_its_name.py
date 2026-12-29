"""Field case: a cable feeds a unit's connector pins; each pin stands a power symbol, so no wire or reference names the cable (R6599 point 5)."""

from typing import NamedTuple

import fransys as fr
import pytest
from _drawn_pages import drawn_pages
from _expected_codes import expect_codes
from _model_build_cover import unit_document
from fransys.colours import BU


class _Io(NamedTuple):
    j1: fr.Device


@fr.unit("demo-fed", revision=1, interface_version=1, date="2026-12-22", text="1", by="AB")
def _fed(d: fr.Design) -> _Io:
    j1 = d.device("J1", "DEMO-IO-2X", interface=True)
    d.dc_supply("24VDC", plus=j1.x1[1], minus=j1.x1[2], voltage=24)
    fr.series(j1.x1[1], d.device("H1", "DEMO-LAMP-24").lamp, j1.x1[2], wire=(BU, 0.5))
    d.unused(j1.x2)
    return _Io(j1)


@pytest.mark.parametrize(("second", "named"), [("W1", "-W1 "), ("W2", "-W1 -W2 ")])
def test_a_cable_core_landing_on_a_power_symbol_keeps_its_name(second: str, named: str) -> None:
    d = fr.design("demo_parts", location="CAB")
    supply = d.dc_supply("24VDC", d.device("G1", "DEMO-PSU-24"))
    unit = d.add(_fed, "U1")
    cable = d.cable("W1", "DEMO-CBL-4G1.5", length_m=2)
    cable.core(1, supply.plus.pin, unit.j1.x1[1])
    other = cable if second == "W1" else d.cable(second, "DEMO-CBL-4G1.5", length_m=2)
    other.core(2, supply.minus.pin, unit.j1.x1[2])
    built = fr.build(d, unit_document(unit))
    expect_codes(built, "UNPRINTED_SET")  # G1 stands in the container, which this document does not print
    lines = [t.text for page in drawn_pages(built.model).values() for t in page.texts if t.kind == "WHERE"]
    assert lines
    assert all(line.startswith(named) for line in lines), lines
    assert not {f.code for f in built.findings} & {"TEXT_HIDES_TEXT", "WHERE_TEXT_FAR"}
