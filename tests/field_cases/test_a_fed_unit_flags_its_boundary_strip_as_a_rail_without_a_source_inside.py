"""Field case: a child unit has no source and declares no supply; its bridged boundary strip carries only the parent's 0 V, flagged rail.
The bug: built alone the unit files RAIL_WITHOUT_POTENTIAL and draws no power symbol, though the parent's supply names the potential (R3822)."""

from typing import NamedTuple

import fransys as fr
from _expected_codes import expect_codes
from _model_build_cover import cabinet_document
from fransys.colours import BU

from fransys_model.layout import PowerSymbol, layout_of

_TB = "DEMO-TB-2.5"


class _Io(NamedTuple):
    x1: fr.TerminalStrip


@fr.unit("demo-fed", revision=1, interface_version=1, date="2026-10-06", text="1", by="AB")
def _fed(d: fr.Design) -> _Io:
    x1 = d.terminal_strip("X1", _TB, 2, bridged=True, rail=True, interface=(1, 2))
    h1 = d.device("H1", "DEMO-LAMP-24")
    fr.series(x1[1].inner, h1.lamp[2], wire=(BU, 0.5))
    x2 = d.terminal_strip("X2", _TB, 2)
    fr.series(h1.lamp[1], x2[1].inner, wire=(BU, 0.5))
    return _Io(x1)


def _unit_alone() -> fr.BuildResult:
    d = fr.design("demo_parts", location="C1")
    d.add(_fed, "U1")
    return fr.build(d)


def _parent() -> fr.BuildResult:
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    psu = d.device("T1", "DEMO-PSU-24")
    d.ac_supply("MAINS", 230, psu.input["L"], n=psu.input["N"])
    d.dc_supply("S", psu)
    unit = d.add(_fed, "U1")
    fr.series(psu.output["-"], unit.x1[1].outer, wire=(BU, 0.5))
    r = fr.build(d, cabinet_document(cab))
    expect_codes(r, "BOUNDARY_UNCONNECTED")  # the strip's second point stays open
    return r


def test_the_parent_build_files_no_rail_without_potential() -> None:
    assert "RAIL_WITHOUT_POTENTIAL" not in {f.code for f in _parent().findings}


def test_the_unit_alone_files_no_rail_without_potential_and_draws_the_power_symbol() -> None:
    result = _unit_alone()
    assert "RAIL_WITHOUT_POTENTIAL" not in {f.code for f in result.findings}
    assert any(s.symbol.startswith("power-supply") for s in layout_of(result.model, PowerSymbol).values())
