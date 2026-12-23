"""Field case: relay module coils joined to header pins, wired only at the header.
The bug: a coil fed from 24 V and 0 V was not drawn and not reported; one switched by a button, or looped, raised on a stub.
Fixed by R6875 (JOIN-IS-COPPER): a join is copper, so the drawing reads the whole pin."""

from typing import Any, NamedTuple

import fransys as fr
import pytest
from _drawn_pages import drawn_pages
from _model_build_cover import unit_document

from fransys_model.derive.designation import port_designation
from fransys_model.layout import PowerSymbol, layout_of


class _Open(NamedTuple):
    pass


def _loop(u: Any) -> None:
    """Two modules whose header pins are wired only to each other, so the loop has no other end."""
    a1, a2 = (u.device(name, "DEMO-RELAY-MOD-2") for name in ("A1", "A2"))
    fr.series(a1.j1[1], a2.j1[1])
    fr.series(a1.j1[2], a2.j1[2])


def _supply(u: Any) -> None:
    psu = u.device("G1", "DEMO-PSU-24")
    dc = u.dc_supply("24VDC", psu.output)
    a1, a2 = (u.device(name, "DEMO-RELAY-MOD-2") for name in ("A1", "A2"))
    fr.series(a1.j1[1], a2.j1[1])
    fr.series(a1.j1[2], a2.j1[2])
    fr.series(dc.plus, a1.j1[1])
    fr.series(dc.minus, a1.j1[2])


def _button(u: Any) -> None:
    dc = u.dc_supply("24VDC", u.device("G1", "DEMO-PSU-24").output)
    button = u.device("S1", "DEMO-PB-NC")
    a1 = u.device("A1", "DEMO-RELAY-MOD-2")
    fr.series(dc.plus, button.sw, a1.j1[1])
    fr.series(a1.j1[2], dc.minus)


_CASES = {
    "supply": (_supply, 2),
    "button": (_button, 1),
    "loop": (_loop, 2),
}


def _build(wiring: Any) -> fr.BuildResult:
    @fr.unit("fld-joined-pin", revision=1, interface_version=1, date="2026-12-23", text="t", by="X")
    def _unit(u: Any) -> _Open:
        wiring(u)
        return _Open()

    design = fr.design("demo_parts")
    design.add(_unit, "U1")
    return fr.build(design, unit_document("fld-joined-pin"))


@pytest.mark.parametrize("name", _CASES)
def test_every_wired_coil_is_drawn(name: str) -> None:
    wiring, coils = _CASES[name]
    model = _build(wiring).model
    assert sum(s.key == "operating-device" for d in drawn_pages(model).values() for s in d.symbols) == coils


def test_a_coil_fed_at_its_header_pins_stands_its_rail_symbols_at_its_own_pins() -> None:
    model = _build(_supply).model
    stood = {port_designation(model, s.port) for s in layout_of(model, PowerSymbol).values()}
    assert {"-U1-A1:A1", "-U1-A1:A2", "-U1-A2:A1", "-U1-A2:A2"} <= stood


def _fed(u: Any, wiring: str) -> None:
    """The 24 V input on J2 (R6876), each pin wired to a terminal or a rail, or the rail through a terminal."""
    module, strip = u.device("A1", "DEMO-RELAY-MOD-2"), u.terminal_strip("X1", "DEMO-TB-2.5", 2)
    dc = u.dc_supply("24VDC", u.device("G1", "DEMO-PSU-24").output)
    plus, minus = {
        "terminal and rail": (strip[1], dc.minus),
        "rail and rail": (dc.plus, dc.minus),
        "terminal and terminal": (strip[1], strip[2]),
        "rail through a terminal": (strip[1], dc.minus),
    }[wiring]
    if wiring == "rail through a terminal":
        fr.series(dc.plus, strip[1])
    fr.series(plus, module.j2[1])
    fr.series(module.j2[2], minus)


@pytest.mark.parametrize("wiring", ["terminal and rail", "rail and rail", "terminal and terminal", "rail through a terminal"])
def test_a_joined_supply_input_shows_both_its_pin_names_once(wiring: str) -> None:
    model = _build(lambda u: _fed(u, wiring)).model
    printed = [v for d in drawn_pages(model).values() for s in d.symbols for _, v in s.slots] + [
        t.text for d in drawn_pages(model).values() for t in d.texts
    ]
    assert (printed.count("L+"), printed.count("M")) == (1, 1)


@pytest.mark.parametrize("wiring", ["terminal and rail", "rail and rail", "terminal and terminal", "rail through a terminal"])
def test_a_joined_supply_input_stands_no_second_power_symbol(wiring: str) -> None:
    model = _build(lambda u: _fed(u, wiring)).model
    stood = {port_designation(model, s.port) for s in layout_of(model, PowerSymbol).values()}
    assert not {"-U1-A1:L+", "-U1-A1:M"} & stood


def test_an_earthed_function_pin_keeps_its_symbol_when_its_header_pin_is_wired() -> None:
    def wiring(u: Any) -> None:
        module, strip = u.device("A1", "DEMO-RELAY-MOD-2"), u.terminal_strip("X1", "DEMO-TB-2.5", 2)
        fr.series(strip[1], module.j2[2])
        fr.earth(module.in24.M)

    model = _build(wiring).model
    assert [(port_designation(model, s.port), s.symbol) for s in layout_of(model, PowerSymbol).values()] == [("-U1-A1:M", "protective-earth")]
