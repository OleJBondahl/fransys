"""Fact 5: a rail pin stands a power symbol with no wire; a wire or a signal pin never does."""
# NODE_POTENTIAL_CONFLICT 1 per default-salt build set: refusal or induced finding, asserted through expect_codes.
# NODE_SHORTED 1 per default-salt build set: refusal or induced finding, asserted through expect_codes.

from typing import TYPE_CHECKING, Any, NamedTuple

import fransys as fr
import pytest
from _drawn_pages import drawn_pages
from _factory import built as built_once
from _field_designs import fc_design
from _model_build_cover import cabinet_document
from fransys.colours import BU, GNYE

from fransys_model.derive import (
    boundary_rail_wires,
    conductor_ends,
    connected_ports,
    drawn_stands,
    function_scopes,
    is_bridge,
    is_pe_conductor,
    is_pe_pin,
    is_rail_terminal,
    port_rails,
    power_ends_split,
    power_identity,
    rail_drawn_by,
    rail_source_unit,
    terminal_items,
    terminal_rows,
    terminal_strips,
    wire_rows,
)
from fransys_model.derive.designation import port_designation
from fransys_model.derive.facts.item_of_port import item_of_port
from fransys_model.derive.power import drawn_conductors, earth_listed, has_drawn_end, one_zero_volt, port_power_kind
from fransys_model.derive.printed_power import port_power_text
from fransys_model.derive.stands import hidden_pins, stands
from fransys_model.layout import PowerSymbol, layout_of
from fransys_model.vocab import PowerKind
from fransys_model.vocab.tables import conductors, functions, items, terminals

if TYPE_CHECKING:
    from pathlib import Path

    from fransys_author.surface import Location

    from fransys_model.kernel import Id, Model
    from fransys_model.vocab import Terminal

_WIRE = (BU, 0.5)


def _build() -> fr.BuildResult:
    """A 24 V PSU feeds three lamps; PE on motors M4-M6 (three ports) and M12-M13 (two); a wire P10-P11; a second PSU wired to P8."""
    d = fr.design("demo_parts")
    with d.group("G", "Group"):
        psu = d.device("T1", "DEMO-PSU-24")
        lamps = [d.device(f"P{i}", "DEMO-LAMP-24") for i in range(1, 4)]
        earthed = [d.device(f"M{i}", "DEMO-MOTOR-4KW") for i in (4, 5, 6)]
        pair = [d.device(f"M{i}", "DEMO-MOTOR-4KW") for i in (12, 13)]
        signal = [d.device(f"P{i}", "DEMO-LAMP-24") for i in (10, 11)]
        psu2 = d.device("T2", "DEMO-PSU-24")
        lone = d.device("P8", "DEMO-LAMP-24")
    d.dc_supply("24VDC", psu, names=("P24", "P0"))
    for src, lamp in zip((getattr(psu.output, "+"), *(x[1] for x in lamps)), lamps, strict=False):  # a pin takes two conductors: loop pin to pin
        fr.series(src, lamp[1], wire=_WIRE)
    every = (*lamps, *signal)
    for src, lamp in zip((getattr(psu.output, "-"), *(x[2] for x in every)), every, strict=False):
        fr.series(src, lamp[2], wire=_WIRE)
    fr.series(earthed[0].motor.PE, earthed[1].motor.PE, wire=(GNYE, 0.75))
    fr.series(earthed[1].motor.PE, earthed[2].motor.PE, wire=(GNYE, 0.75))
    fr.earth(*(m.motor.PE for m in earthed))
    fr.series(pair[0].motor.PE, pair[1].motor.PE, wire=(GNYE, 0.75))
    fr.earth(*(m.motor.PE for m in pair))
    fr.series(signal[0][1], signal[1][1], wire=_WIRE)
    d.dc_supply("SOLO", psu2, names=("SOLO_24", "SOLO_0"))
    fr.series(getattr(psu2.output, "+"), lone[1], wire=_WIRE)
    fr.series(getattr(psu2.output, "-"), lone[2], wire=_WIRE)
    return built_once(d)


@pytest.fixture(scope="module")
def model() -> Model:
    return _build().model


def _port(model: Model, tag: str, name: str) -> Id[Terminal]:
    """The port `name` of the device tagged `tag`."""
    (item,) = (i for i in items(model).values() if i.tag is not None and i.tag.text == tag)
    fns = {f.id for f in functions(model).values() if f.item == item.id}
    return next(p.id for p in terminals(model).values() if p.function in fns and p.name == name)


def test_rail_pins_stand_their_power_kind(model: Model) -> None:
    result = stands(model)
    assert result[_port(model, "P1", "1")] is PowerKind.SUPPLY
    assert result[_port(model, "P3", "1")] is PowerKind.SUPPLY
    assert result[_port(model, "P1", "2")] is PowerKind.GROUND
    assert {_port(model, tag, "PE") for tag in ("M4", "M5", "M6")}.isdisjoint(result)  # chained by authored wires: drawn wires, no earth symbol


@pytest.mark.rule("G08-POWER")
def test_a_symbol_prints_its_text_for_a_supply_its_rails_and_source_for_a_ground_and_pe_for_earth(model: Model) -> None:
    """The one identity the stands and the drawn netlist both join by (R3699); one set draws every pin, so no group is split."""
    supply, ground, earth = (_port(model, tag, pin) for tag, pin in (("P1", "1"), ("P1", "2"), ("M5", "PE")))
    assert power_identity(model, supply, PowerKind.SUPPLY, "24V") == "24V"
    assert power_identity(model, ground, PowerKind.GROUND, "ignored") == (port_rails(model, ground), rail_source_unit(model, ground))
    assert power_identity(model, earth, PowerKind.PE, None) == "PE"
    assert power_ends_split(model) == ()


def test_a_two_port_earth_net_is_a_wire_as_a_two_port_24v_net_is(model: Model) -> None:
    """Can-fail (R1289): a PE branch with no port-count test makes M12 stand the earth symbol."""
    result = stands(model)
    assert _port(model, "M12", "PE") not in result
    assert _port(model, "M13", "PE") not in result


def test_a_pin_that_stands_a_symbol_is_connected_by_its_stand() -> None:
    """Can-fail (R1289): without the stand clause in `connected_ports` the lone pin, whose peers are all rail terminals, is unconnected."""
    d = fr.design("demo_parts")
    with d.group("F", "Group"):
        pe = d.terminal_strip("PE", "DEMO-TB-2.5", 2).run("L", 2, bridged=True, rail=fr.PE)
        motor = d.device("M1", "DEMO-MOTOR-4KW")
        fr.earth(motor.motor.PE, pe[1].outer, pe[2].outer)
    model = built_once(d).model
    assert stands(model)
    assert set(stands(model)) <= connected_ports(model)


def _rail_design() -> fr.Design:
    """A flagged and an unflagged bridged strip, a lamp on each."""
    d = fr.design("demo_parts")
    with d.group("F", "Group"):
        live = d.terminal_strip("X1", "DEMO-TB-2.5", 3).run("L", 3, bridged=True, rail=fr.L_PLUS)
        zero = d.terminal_strip("A1", "DEMO-TB-2.5", 3).run("L", 3, bridged=True)
        lamp = d.device("P1", "DEMO-LAMP-24")
        fr.series(lamp.lamp[1], live[2].outer, wire=_WIRE)
        fr.series(lamp.lamp[2], zero[2].outer, wire=_WIRE)
        d.dc_supply("S", plus=live[1], minus=zero[1], voltage=24)
    return d


def test_a_declared_group_is_a_rail_terminal_and_an_unflagged_bridged_group_is_not() -> None:
    """Can-fail: an `is_rail_terminal` that is always False fails the first assert."""
    model = built_once(_rail_design()).model
    by_terminal = {t: is_rail_terminal(model, t) for t in terminal_items(model)}
    assert sum(by_terminal.values()) == 3
    assert not all(by_terminal.values())


def _flagged_strip_case(lamps: int) -> Model:
    """`lamps` lamp pins wired to the one flagged terminal of a strip, on 24 V."""
    d = fr.design("demo_parts")
    with d.group("F", "Group"):
        flag = d.terminal_strip("X1", "DEMO-TB-2.5-TWIN", 1).run("L", 1, rail=fr.L_PLUS)
        zero = d.terminal_strip("A1", "DEMO-TB-2.5", lamps).run("L", lamps)
        devices = [d.device(f"P{i}", "DEMO-LAMP-24") for i in range(1, lamps + 1)]
        for k, lamp in enumerate(devices, 1):
            fr.series(lamp[1], flag[1].outer, wire=_WIRE)
            fr.series(lamp[2], zero[k].outer, wire=_WIRE)
        d.dc_supply("S", plus=flag[1], minus=zero[1], voltage=24)
    return built_once(d).model


def test_a_rail_terminal_port_maps_to_the_stands_of_its_net_and_no_stand_maps_to_itself() -> None:
    """Can-fail (KI-732): a `rail_drawn_by` that is empty fails the first assert; one that lists a stand as a key, the second."""
    model = _flagged_strip_case(2)
    drawn_by = rail_drawn_by(model)
    assert drawn_by
    assert all(pins and set(pins) <= stands(model).keys() for pins in drawn_by.values())
    assert not drawn_by.keys() & stands(model).keys()


class _Rail(NamedTuple):
    rail: fr.TerminalBlock
    ground: fr.TerminalBlock


@fr.unit("demo-rail-box", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _rail_box(u: fr.Design) -> _Rail:
    u.location("C1", "Cabinet")
    psu, lamp = u.device("T1", "DEMO-PSU-24"), u.device("P1", "DEMO-LAMP-24")
    x1 = u.terminal_strip("X1", "DEMO-TB-2.5-TWIN", interface=True)
    plus, minus = x1.run("24V", 2, bridged=True, rail=fr.L_PLUS), x1.run("GND", 2, bridged=True, rail=fr.M)
    dc = u.dc_supply("24V", plus=getattr(psu.output, "+"), minus=getattr(psu.output, "-"), voltage=24)
    fr.series(dc.plus.pin, plus[1].inner, wire=("RD", 0.75))
    fr.series(dc.minus.pin, minus[1].inner, wire=("BK", 0.75))
    fr.series(plus[1].inner, lamp.lamp[1], wire=("RD", 0.75))
    fr.series(minus[1].inner, lamp.lamp[2], wire=("BK", 0.75))
    u.unused(plus[1])
    u.unused(minus[1])
    return _Rail(plus[2], minus[2])


def test_a_port_that_ends_a_boundary_rail_wire_maps_to_the_inside_pins_that_stand_its_symbol(tmp_path: Path) -> None:
    """Can-fail (R2963): a `rail_drawn_by` that drops the boundary-wired terminal port loses the inner pin the wire's other end reaches."""
    d = fr.design("demo_parts", location="C1")
    cabinet = d.location("C1", "Cabinet")
    box = d.add(_rail_box, "U1")
    terminal = box.rail
    h1 = d.device("H1", "DEMO-LAMP-24")
    fr.series(terminal.outer, h1.lamp[1], wire=("RD", 0.75))
    fr.series(h1.lamp[2], box.ground.outer, wire=("BK", 0.75))
    (tmp_path / "c.md").write_text("# C\n", encoding="utf-8")
    preset = fr.DocumentPreset.CABINET_SCHEMATIC
    model = built_once(d, fr.document(preset, "demo-rail-box", cover=tmp_path / "c.md"), fr.document(preset, cabinet, cover=tmp_path / "c.md")).model
    wired = {p for w in boundary_rail_wires(model) for p in conductor_ends(model, w)}
    drawn_by = rail_drawn_by(model)
    assert {p for p in drawn_by if p in wired}
    assert all(pins and set(pins) <= stands(model).keys() for pins in drawn_by.values())


def _pe_cabinet(tmp_path: Path, *, hide: bool = False, rail: bool = True) -> fr.BuildResult:
    """A PE strip (a flagged rail unless `rail` is off) with its jumper; a motor wired to A1, its PE pin wired to the strip; A1:4 wired to A2."""
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    bar = d.terminal_strip("X1", "DEMO-TB-2.5", pe="DEMO-TB-PE-2.5").run("PE", 2, bridged=True, rail=fr.PE if rail else None)
    motor = d.device("M1", "DEMO-MOTOR-4KW")
    zero = d.terminal_strip("A1", "DEMO-TB-2.5", 4).run("L", 4)
    for k, pin in enumerate("UVW", 1):
        fr.series(getattr(motor.motor, pin), zero[k].outer, wire=_WIRE)
    fr.series(motor.motor.PE, bar[1].inner, wire=(GNYE, 2.5))
    fr.earth(motor.motor.PE, bar[1])
    other = d.terminal_strip("A2", "DEMO-TB-2.5", 1)
    fr.series(zero[4].inner, other[1].inner, wire=_WIRE)
    tmp_path.mkdir(parents=True, exist_ok=True)
    (tmp_path / "c.md").write_text("# C\n", encoding="utf-8")
    doc = fr.document(fr.DocumentPreset.CABINET_SCHEMATIC, cab, cover=tmp_path / "c.md")
    path = tmp_path / "fransys.toml"
    path.write_text(f"[export]\nhide_pe = {str(hide).lower()}\n", encoding="utf-8")
    return built_once(d, doc, settings=fr.settings(path))


def test_the_pe_conductors_are_the_wire_and_the_jumper_on_the_pe_rail_terminals(tmp_path: Path) -> None:
    """Can-fail (model-0435): a predicate that names no PE-rail end leaves the set empty or takes the lamp's wire."""
    model = _pe_cabinet(tmp_path).model
    pe = {c for c in conductors(model) if is_pe_conductor(model, c)}
    assert len(pe) == 2
    assert all(
        any(is_rail_terminal(model, item_of_port(model, p)) and port_power_kind(model, p) is PowerKind.PE for p in conductor_ends(model, c))
        for c in pe
    )
    assert {c for c in conductors(model) if is_bridge(model, c)} <= pe
    drawn_by = rail_drawn_by(model)
    assert _port(model, "M1", "PE") in {p for pins in drawn_by.values() for p in pins}


@pytest.mark.parametrize("rail", [True, False])
def test_hide_pe_leaves_out_exactly_the_pe_conductors_and_the_lists_keep_them(tmp_path: Path, *, rail: bool) -> None:
    """Can-fail (model-0435): a filter that takes one more or one fewer conductor, or one the lists read, breaks the sets or the rows."""
    shown, hidden = _pe_cabinet(tmp_path / "a", rail=rail).model, _pe_cabinet(tmp_path / "b", hide=True, rail=rail).model
    pe = {c for c in conductors(shown) if is_pe_conductor(shown, c)}
    assert len(pe) == 2  # the motor's PE wire and the strip's jumper
    assert set(conductors(hidden)) - drawn_conductors(hidden) == pe | {c for c in conductors(hidden) if is_bridge(hidden, c)}
    assert set(conductors(shown)) - drawn_conductors(shown) == {c for c in conductors(shown) if is_bridge(shown, c)}
    assert wire_rows(shown) == wire_rows(hidden)
    assert [terminal_rows(shown, x) for x in sorted(terminal_strips(shown), key=str)] == [
        terminal_rows(hidden, x) for x in sorted(terminal_strips(hidden), key=str)
    ]


def test_hide_pe_draws_no_protective_earth_and_every_other_connection_with_cnd_0(tmp_path: Path) -> None:
    """Can-fail (el-0119): an option that left the stand or the PE wire in, or took a A1 wire out, shows a PE symbol or a CND finding."""
    shown, hidden = _pe_cabinet(tmp_path / "a"), _pe_cabinet(tmp_path / "b", hide=True)
    assert PowerKind.PE in stands(hidden.model).values()
    assert PowerKind.PE not in drawn_stands(hidden.model).values()
    assert PowerKind.PE in drawn_stands(shown.model).values()
    assert "CONNECTION_NOT_DRAWN" not in {f.code for f in fr.check(hidden)}
    assert {f: function_scopes(shown.model, f) for f in functions(shown.model)} == {
        f: function_scopes(hidden.model, f) for f in functions(hidden.model)
    }
    assert "protective-earth" in [s.symbol for s in layout_of(shown.model, PowerSymbol).values()]
    assert "protective-earth" not in [s.symbol for s in layout_of(hidden.model, PowerSymbol).values()]


def _page_svg(result: fr.BuildResult, folder: Path) -> str:
    """The compiled SVG of every page of `result`, joined."""
    fr.write(result, folder / "out", intermediates=folder / "inter")
    return "".join(p.read_text("utf-8") for p in sorted((folder / "inter").glob("layout.page-*.svg")))


def test_hide_pe_leaves_no_pe_pin_ink_on_the_motor_page(tmp_path: Path) -> None:
    """Can-fail (model-0435): without the PE stroke bound to its port, or without the marking drop, the PE polyline or its text stays."""
    shown = _page_svg(_pe_cabinet(tmp_path / "a"), tmp_path / "a")
    hidden = _page_svg(_pe_cabinet(tmp_path / "b", hide=True), tmp_path / "b")
    pe_lead = 'points="6.5625,-3.75 10,-8.125 10,-12.5"'
    assert pe_lead in shown
    assert ">PE</text>" in shown
    assert pe_lead not in hidden
    assert ">PE</text>" not in hidden
    assert all(f">{pin}</text>" in hidden for pin in "UVW")


def _lamps_fed(d: fr.Design, feed: Any, *taps: Any) -> None:
    """A 24 V PSU wired to `feed`, and one lamp per tap wired to it and to the PSU's 0 V."""
    with d.group("G", "Group"):
        psu = d.device("T1", "DEMO-PSU-24")
        lamps = [d.device(f"H{k}", "DEMO-LAMP-24") for k in range(1, len(taps) + 1)]
    d.ac_supply("MAINS", 230, psu.input.L, n=psu.input.N)
    d.dc_supply("S", psu)
    fr.series(getattr(psu.output, "+"), feed, wire=_WIRE)
    for tap, lamp in zip(taps, lamps, strict=True):
        fr.series(tap, lamp.lamp[1], wire=_WIRE)
        fr.series(getattr(psu.output, "-"), lamp.lamp[2], wire=_WIRE)


def _bridged_model(d: fr.Design, cab: Location) -> Model:
    return built_once(d, cabinet_document(cab)).model


def _stand_kinds(model: Model) -> dict[str, PowerKind]:
    return {port_designation(model, p): k for p, k in stands(model).items()}


def _bridged_strip(title: str, strip: str, part: str, **run: Any) -> tuple[fr.Design, Location, Any]:
    d = fc_design(title, location="CAB")
    cab = d.location("CAB", "Cabinet")
    return d, cab, d.terminal_strip(strip, part).run("24V", 2, bridged=True, **run)


@pytest.mark.rule("G08-POWER")
def test_a_bridged_pin_draws_no_power_symbol_and_only_its_real_wires() -> None:
    """A bridged, unflagged fused strip fed by one wire, each terminal feeding one device: the bridge draws no power symbol (R3641)."""
    d, cab, run = _bridged_strip("Fused", "XF", "DEMO-TB-FUSE-2.5-TWIN")
    _lamps_fed(d, run[1].inner, run[1].outer, run[2].outer)
    model = _bridged_model(d, cab)
    assert any(i.tag is not None and i.tag.text == "XF" for i in items(model).values())
    assert drawn_pages(model)
    symbols = [port_designation(model, s.port) for s in layout_of(model, PowerSymbol).values()]
    assert [p for p in symbols if p.startswith(("-XF", "-T1:+"))] == []
    assert {"-T1:-"} <= set(symbols)


@pytest.mark.rule("G08-POWER")
def test_a_flagged_rail_keeps_its_symbols_at_each_device_pin_whose_terminal_is_bridged() -> None:
    d, cab, run = _bridged_strip("Rail", "XR", "DEMO-TB-2.5", rail=fr.L_PLUS)
    _lamps_fed(d, run[1].inner, run[1].outer, run[2].outer)
    kinds = _stand_kinds(_bridged_model(d, cab))
    assert {kinds.get("-H1:1"), kinds.get("-H2:1")} == {PowerKind.SUPPLY}, kinds
    assert not [p for p in kinds if p.startswith("-XR")]


def _earthed_motors(*, flagged: bool) -> dict[str, PowerKind]:
    d = fc_design("PE", location="CAB")
    cab = d.location("CAB", "Cabinet")
    bar = d.terminal_strip("XP", "DEMO-TB-2.5", pe="DEMO-TB-PE-2.5").run("PE", 3, bridged=True, rail=fr.PE if flagged else None)
    m1, m2 = d.device("M1", "DEMO-MOTOR-4KW"), d.device("M2", "DEMO-MOTOR-4KW")
    for k, motor in enumerate((m1, m2), 1):
        fr.series(motor.motor.PE, bar[k].inner, wire=(GNYE, 2.5))
        fr.earth(motor.motor.PE, bar[k])
    return _stand_kinds(_bridged_model(d, cab))


@pytest.mark.rule("G08-POWER")
def test_an_unflagged_pe_strip_stands_no_symbol_at_its_terminals_or_the_pins_wired_to_them() -> None:
    """R4001: the rail flag decides; an unflagged PE terminal draws as a terminal with its wires (was: a symbol on each of its ports)."""
    assert _earthed_motors(flagged=False) == {}


@pytest.mark.rule("G08-POWER")
def test_a_flagged_pe_strip_keeps_its_symbols_at_each_device_pe_pin() -> None:
    kinds = _earthed_motors(flagged=True)
    assert {kinds.get("-M1:PE"), kinds.get("-M2:PE")} == {PowerKind.PE}, kinds
    assert not [p for p in kinds if p.startswith("-XP")]


@pytest.mark.rule("G08-POWER")
def test_a_pin_wired_to_a_bridged_terminal_prints_the_potential_of_the_whole_net() -> None:
    d = fc_design("Text", location="CAB")
    cab = d.location("CAB", "Cabinet")
    run = d.terminal_strip("XF", "DEMO-TB-2.5", 3, bridged=True)
    _lamps_fed(d, run[1].inner, run[2].inner, run[3].inner)
    model = _bridged_model(d, cab)
    texts = {port_designation(model, p): port_power_text(model, p) for p in stands(model)}
    assert [texts.get("-H1:1"), texts.get("-H2:1")] == ["24V", "24V"], texts


@pytest.mark.rule("G08-POWER")
def test_has_drawn_end_is_a_wired_end_and_not_a_bridge_a_hidden_pe_wire_or_a_bare_pin(tmp_path: Path) -> None:
    """Model-0500: wired true; a bridge-only terminal port, a `hide_pe` PE wire's end and a pin no conductor reaches are false."""
    d, cab, run = _bridged_strip("Ends", "XF", "DEMO-TB-FUSE-2.5-TWIN")
    _lamps_fed(d, run[1].inner, run[1].outer, run[2].outer)
    model = _bridged_model(d, cab)
    ends = {port_designation(model, p): has_drawn_end(model, p) for p in terminals(model)}
    assert ends["-H1:1"], ends
    assert not ends["-T1:L"], "no conductor: the supply is declared, not wired"
    bridge_only = [p for p in terminals(model) if conductors_at_bridge_only(model, p)]  # by port: two ports share -XF:24V:1
    assert bridge_only
    assert not any(has_drawn_end(model, p) for p in bridge_only)
    shown, hidden = _pe_cabinet(tmp_path / "a").model, _pe_cabinet(tmp_path / "b", hide=True).model
    assert has_drawn_end(shown, _port(shown, "M1", "PE"))
    assert not has_drawn_end(hidden, _port(hidden, "M1", "PE"))


def conductors_at_bridge_only(model: Model, port: Id[Terminal]) -> bool:
    """Whether every conductor at `port` is a bridge and at least one is."""
    here = [c for c in conductors(model) if port in conductor_ends(model, c)]
    return bool(here) and all(is_bridge(model, c) for c in here)


@pytest.mark.rule("G08-POWER")
def test_hidden_pins_are_the_stand_ports_left_off_that_no_drawn_conductor_reaches(tmp_path: Path) -> None:
    """Model-0500: a `hide_pe` PE pin and an open supply pin are hidden pins; a wired pin the sheets draw is not."""
    shown, hidden = _pe_cabinet(tmp_path / "a").model, _pe_cabinet(tmp_path / "b", hide=True).model
    pe = _port(hidden, "M1", "PE")
    assert pe in hidden_pins(hidden)
    assert pe not in hidden_pins(shown)
    left_off = {p for p, kind in stands(hidden).items() if kind is PowerKind.PE or not (has_drawn_end(hidden, p) or earth_listed(hidden, p))}
    assert hidden_pins(hidden) == left_off | {p for p in terminals(hidden) if is_pe_pin(hidden, p)}


def test_hide_pe_hides_every_pe_pin_and_a_conductor_is_pe_by_its_pins(tmp_path: Path) -> None:
    """Can-fail (R5555): `hidden_pins` that misses a PE pin printed with no wire; `is_pe_conductor` reads `is_pe_pin` of its ends."""
    shown, hidden = _pe_cabinet(tmp_path / "a").model, _pe_cabinet(tmp_path / "b", hide=True).model
    pins = {p for p in terminals(hidden) if is_pe_pin(hidden, p)}
    assert pins
    assert pins <= hidden_pins(hidden)
    assert hidden_pins(shown) == {p for p in stands(shown) if not (has_drawn_end(shown, p) or earth_listed(shown, p))}
    assert all(is_pe_conductor(shown, c) == any(is_pe_pin(shown, p) for p in conductor_ends(shown, c)) for c in conductors(shown))


@pytest.mark.rule("G08-POWER")
def test_two_zero_volt_potentials_each_print_their_name_and_one_prints_none(model: Model) -> None:
    assert port_power_text(model, _port(model, "P1", "2")) == "P0"
    for joined in (True, False):
        d = fr.design("demo_parts")
        psu, lamp = d.device("T1", "DEMO-PSU-24"), d.device("P1", "DEMO-LAMP-24")
        d.dc_supply("24V", psu)
        run = d.terminal_strip("X", "DEMO-TB-2.5", 2).run("M", 2, bridged=True, rail=fr.M)
        fr.series(lamp[2], run[2].inner, wire=_WIRE)
        if joined:
            fr.series(getattr(psu.output, "-"), run[1].inner, wire=_WIRE)
        assert one_zero_volt(built_once(d).model) is joined
