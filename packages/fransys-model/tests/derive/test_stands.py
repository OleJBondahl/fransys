"""Fact 5: a rail pin stands a power symbol with no wire; a wire or a signal pin never does."""
# NET_POTENTIAL_CONFLICT 1 per default-salt build set: refusal or induced finding, asserted through expect_codes.
# NET_SHORTED 1 per default-salt build set: refusal or induced finding, asserted through expect_codes.

from typing import TYPE_CHECKING, Any, NamedTuple

import fransys as fr
import pytest
from _drawn_pages import drawn_pages
from _expected_codes import expect_codes
from _factory import built as built_once
from _field_designs import fc_design
from _model_build_cover import cabinet_document
from fransys.colours import BU, GNYE

from fransys_model.checks.rails import check_rails
from fransys_model.derive import (
    boundary_rail_wires,
    conductor_ends,
    connected_ports,
    drawn_stands,
    function_scopes,
    is_bridge,
    is_pe_conductor,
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
from fransys_model.derive.power import drawn_conductors, has_drawn_end, port_power_kind
from fransys_model.derive.printed_power import port_power_text
from fransys_model.derive.stands import hidden_pins, stands
from fransys_model.layout import PowerSymbol, layout_of
from fransys_model.vocab import PowerKind
from fransys_model.vocab.tables import conductors, functions, items, ports

if TYPE_CHECKING:
    from pathlib import Path

    from fransys_author.surface import Location

    from fransys_model.kernel import Id, Model
    from fransys_model.vocab import Port

_WIRE = (BU, 0.5)


class _Pair(NamedTuple):
    x: Any
    w: Any


class _Nothing(NamedTuple):
    pass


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
    for src, lamp in zip((psu.output["+"], *(x[1] for x in lamps)), lamps, strict=False):  # a pin takes two conductors: loop pin to pin
        fr.series(src, lamp[1], wire=_WIRE)
    every = (*lamps, *signal)
    for src, lamp in zip((psu.output["-"], *(x[2] for x in every)), every, strict=False):
        fr.series(src, lamp[2], wire=_WIRE)
    fr.series(earthed[0].motor["PE"], earthed[1].motor["PE"], wire=(GNYE, 0.75))
    fr.series(earthed[1].motor["PE"], earthed[2].motor["PE"], wire=(GNYE, 0.75))
    fr.earth(*(m.motor["PE"] for m in earthed))
    fr.series(pair[0].motor["PE"], pair[1].motor["PE"], wire=(GNYE, 0.75))
    fr.earth(*(m.motor["PE"] for m in pair))
    fr.series(signal[0][1], signal[1][1], wire=_WIRE)
    d.dc_supply("SOLO", psu2, names=("SOLO_24", "SOLO_0"))
    fr.series(psu2.output["+"], lone[1], wire=_WIRE)
    fr.series(psu2.output["-"], lone[2], wire=_WIRE)
    return built_once(d)


@pytest.fixture(scope="module")
def model() -> Model:
    return _build().model


def _port(model: Model, tag: str, name: str) -> Id[Port]:
    """The port `name` of the device tagged `tag`."""
    (item,) = (i for i in items(model).values() if i.tag == tag)
    fns = {f.id for f in functions(model).values() if f.item == item.id}
    return next(p.id for p in ports(model).values() if p.function in fns and p.name == name)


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
        pe = d.terminal_strip("PE", "DEMO-TB-2.5", 2).run("L", 2, bridged=True, rail=True)
        motor = d.device("M1", "DEMO-MOTOR-4KW")
        fr.earth(motor.motor["PE"], pe[1].outer, pe[2].outer)
    model = built_once(d).model
    assert stands(model)
    assert set(stands(model)) <= connected_ports(model)


def _rail_design(*, flag_second: bool = False, potentials: bool = True, two_units: bool = False) -> fr.Design:
    """A bridged 24 V strip X1 (flagged) and a 0 V strip A1; X2 is a second 24 V strip, flagged when asked."""
    d = fr.design("demo_parts")

    def build(owner: fr.Design, *, second: bool) -> None:
        with owner.group("F", "Group"):
            live = owner.terminal_strip("X1", "DEMO-TB-2.5", 3).run("L", 3, bridged=True, rail=True)
            zero = owner.terminal_strip("A1", "DEMO-TB-2.5", 3).run("L", 3, bridged=True)
            lamp = owner.device("P1", "DEMO-LAMP-24")
            fr.series(lamp.lamp["1"], live[2].outer, wire=_WIRE)
            fr.series(lamp.lamp["2"], zero[2].outer, wire=_WIRE)
            if potentials:
                owner.dc_supply("S", plus=live[1], minus=zero[1], voltage=24)
            if second:
                other = owner.terminal_strip("X2", "DEMO-TB-2.5", 3).run("L", 3, bridged=True, rail=flag_second)
                fr.series(live[3].outer, other[1].outer, wire=_WIRE)

    if two_units:

        @fr.unit("demo-cab", revision=1, interface_version=1, date="2026-10-14", text="first", by="AB")
        def cab(u: fr.Design) -> _Nothing:
            build(u, second=False)
            return _Nothing()

        d.add(cab, "U1", location=None)
        d.add(cab, "U2", location=None)
        return d
    build(d, second=True)
    return d


def test_a_declared_group_is_a_rail_terminal_and_an_unflagged_bridged_group_is_not() -> None:
    """Can-fail: an `is_rail_terminal` that is always False fails the first assert."""
    model = built_once(_rail_design()).model
    by_terminal = {t: is_rail_terminal(model, t) for t in terminal_items(model)}
    assert sum(by_terminal.values()) == 3
    assert not all(by_terminal.values())


def test_two_groups_of_one_potential_in_one_unit_on_one_net_are_two_rails() -> None:
    """R3278 can-fail: the old one-group-per-potential guard raises RAIL_DUPLICATE_POTENTIAL for the bonded second rail.
    The same potential in two units is two rails too: a key without the unit reports the two cabinets as one potential twice."""
    assert [f.code for f in check_rails(built_once(_rail_design(flag_second=True)).model)] == []
    assert [f.code for f in check_rails(built_once(_rail_design(two_units=True)).model)] == []


class _Out(NamedTuple):
    out: fr.Terminal


class _Flagged(NamedTuple):
    first: fr.Run
    second: fr.Run


@fr.unit("demo-g3-src", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _g3_source(u: fr.Design) -> _Out:
    psu = u.device("T1", "DEMO-PSU-24")
    strip = u.terminal_strip("X1", "DEMO-TB-2.5-TWIN", interface=True).run("GND", 1)
    dc = u.dc_supply("24V", plus=psu.output["+"], minus=psu.output["-"], voltage=24, names=("24V", "GND"))
    fr.series(dc.minus.pin, strip[1].inner, wire=_WIRE)
    return _Out(strip[1])


@fr.unit("demo-g3-recv", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _g3_receiver(u: fr.Design) -> _Flagged:
    strip = u.terminal_strip("XR", "DEMO-TB-2.5", interface=True)
    return _Flagged(strip.run("G1", 1, rail=True), strip.run("G2", 1, rail=True))


def _cross_boundary(*, bonded: bool) -> fr.BuildResult:
    """A receiving unit flags two strips fed by two source units: joined only by wiring outside it when `bonded`, else on two nets."""

    @fr.unit("demo-g3-top", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
    def top(u: fr.Design) -> _Nothing:
        one, two, recv = u.add(_g3_source, "X3"), u.add(_g3_source, "X4"), u.add(_g3_receiver, "R1")
        fr.series(one.out.outer, recv.first[1].outer, wire=_WIRE)
        fr.series(two.out.outer, recv.second[1].outer, wire=_WIRE)
        if bonded:
            fr.series(one.out.outer, two.out.outer, wire=_WIRE)
        return _Nothing()

    d = fr.design("demo_parts", location="C1")
    d.location("C1", "Cabinet")
    d.add(top, "U1")
    return built_once(d)


@pytest.mark.parametrize("bonded", [False, True])
def test_two_flagged_strips_joined_only_across_a_unit_boundary_are_refused(*, bonded: bool) -> None:
    """R3336 can-fail: a guard that reads the whole net (or none) lets the bonded or unbonded pair through; the fix text names UTW-G1."""
    result = _cross_boundary(bonded=bonded)
    expect_codes(result, "RAIL_DUPLICATE_POTENTIAL")
    (found,) = [f for f in check_rails(result.model) if f.code == "RAIL_DUPLICATE_POTENTIAL"]
    assert "UTW-G1" in found.message


def test_a_group_with_no_potential_is_an_error() -> None:
    """Can-fail: removing the `None` branch leaves the finding out."""
    expect_codes(built_once(_rail_design(potentials=False)), "RAIL_WITHOUT_POTENTIAL")


def test_a_rail_group_on_a_fused_terminal_is_an_error() -> None:
    """Can-fail: removing the fused branch leaves the finding out; its text names the strip tag, not a file line (N7)."""
    d = fr.design("demo_parts")
    with d.group("F", "Group"):
        live = d.terminal_strip("X1", "DEMO-TB-FUSE-2.5", 2).run("L", 2, bridged=True, rail=True)
        zero = d.terminal_strip("A1", "DEMO-TB-2.5", 2).run("L", 2, bridged=True, rail=True)
        d.dc_supply("S", plus=live[1], minus=zero[1], voltage=24)
    result = built_once(d)
    expect_codes(result, "RAIL_ON_FUSED")
    (text,) = [f.message for f in result.findings if f.code == "RAIL_ON_FUSED"]
    assert "strip -X1" in text
    assert ".py:" not in text


def test_a_group_on_two_potentials_has_none_and_is_an_error() -> None:
    """Can-fail (R911 Q7): a `min()` over the potentials picks one of two and the finding goes."""
    d = fr.design("demo_parts")
    with d.group("F", "Group"):
        live = d.terminal_strip("X1", "DEMO-TB-2.5", 3).run("L", 3, bridged=True, rail=True)
        d.dc_supply("S", plus=live[1], minus=live[2], voltage=24)
    expect_codes(built_once(d), "RAIL_WITHOUT_POTENTIAL", "NET_SHORTED", "NET_POTENTIAL_CONFLICT")


def _flagged_strip_case(lamps: int) -> Model:
    """`lamps` lamp pins wired to the one flagged terminal of a strip, on 24 V."""
    d = fr.design("demo_parts")
    with d.group("F", "Group"):
        flag = d.terminal_strip("X1", "DEMO-TB-2.5-TWIN", 1).run("L", 1, rail=True)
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
    rail: fr.Terminal
    ground: fr.Terminal


@fr.unit("demo-rail-box", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _rail_box(u: fr.Design) -> _Rail:
    u.location("C1", "Cabinet")
    psu, lamp = u.device("T1", "DEMO-PSU-24"), u.device("P1", "DEMO-LAMP-24")
    x1 = u.terminal_strip("X1", "DEMO-TB-2.5-TWIN", interface=True)
    plus, minus = x1.run("24V", 2, bridged=True, rail=True), x1.run("GND", 2, bridged=True, rail=True)
    dc = u.dc_supply("24V", plus=psu.output["+"], minus=psu.output["-"], voltage=24)
    fr.series(dc.plus.pin, plus[1].inner, wire=("RD", 0.75))
    fr.series(dc.minus.pin, minus[1].inner, wire=("BK", 0.75))
    fr.series(plus[1].inner, lamp.lamp["1"], wire=("RD", 0.75))
    fr.series(minus[1].inner, lamp.lamp["2"], wire=("BK", 0.75))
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
    fr.series(terminal.outer, h1.lamp["1"], wire=("RD", 0.75))
    fr.series(h1.lamp["2"], box.ground.outer, wire=("BK", 0.75))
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
    bar = d.terminal_strip("X1", "DEMO-TB-2.5", pe="DEMO-TB-PE-2.5").run("PE", 2, bridged=True, rail=rail)
    motor = d.device("M1", "DEMO-MOTOR-4KW")
    zero = d.terminal_strip("A1", "DEMO-TB-2.5", 4).run("L", 4)
    for k, pin in enumerate("UVW", 1):
        fr.series(motor.motor[pin], zero[k].outer, wire=_WIRE)
    fr.series(motor.motor["PE"], bar[1].inner, wire=(GNYE, 2.5))
    fr.earth(motor.motor["PE"], bar[1])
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


def _fused_rails(*, parallel: bool = False) -> tuple[Model, dict[str, Id[Port]]]:
    """A supply and two fuses, in series or in parallel; each fed net declares a supply name and holds three ports."""
    d = fr.design("demo_parts", location="PLANT")
    d.location("PLANT", "Plant")
    l0 = d.location("L0", "Lamps")
    psu = d.device("T1", "DEMO-PSU-24")
    f1, f2 = d.device("F1", "DEMO-FUSE-DC-160"), d.device("F2", "DEMO-FUSE-DC-160")
    lamps = [d.device(f"H{i}", "DEMO-LAMP-24", location=l0).lamp for i in range(4)]
    plus, minus = psu.output["+"], psu.output["-"]
    d.dc_supply("S", plus=plus, minus=minus, voltage=24)
    d.dc_supply("S2", plus=f1[2], minus=minus, voltage=24, names=("V1", "0V"))
    hops = [(plus, f1[1]), (plus, lamps[0]["1"]), (f1[2], lamps[1]["1"])]
    if parallel:
        hops += [(f1[1], f2[1]), (f2[2], f1[2])]
    else:
        d.dc_supply("S3", plus=f2[2], minus=minus, voltage=24, names=("V2", "0V"))
        hops += [(f1[2], f2[1]), (f2[2], lamps[2]["1"]), (f2[2], lamps[3]["1"])]
    for a, b in hops:
        fr.series(a, b, wire=_WIRE)
    fed = lamps[: 2 if parallel else 4]
    for src, lamp in zip((minus, *(x["2"] for x in fed)), fed, strict=False):  # loop pin to pin: a pin takes two conductors
        fr.series(lamp["2"], src, wire=_WIRE)
    built = built_once(d)
    expect_codes(built, "POTENTIAL_IN_TWO_SUPPLIES")  # each fed net declares a supply of its own: the shared 0 V is the known price of the shape
    return built.model, {"supply": plus.id, "f1": f1[2].id, "f2": f2[2].id}


@pytest.mark.rule("G08-POWER")
def test_a_net_behind_two_fuses_prints_its_nearest_device_and_the_supply_net_prints_plain() -> None:
    """supply -> F1 -> F2 -> load: the supply keeps its name, the net behind F1 prints `V1 -F1`, the one behind F2 `V2 -F2`."""
    model, at = _fused_rails()
    assert [port_power_text(model, at[k]) for k in ("supply", "f1", "f2")] == ["24V", "V1 -F1", "V2 -F2"]


@pytest.mark.rule("G08-POWER")
def test_a_net_reached_through_two_fuses_at_one_distance_prints_its_plain_name() -> None:
    """Two parallel fuses feed one net: no one device is nearest, so it prints its plain name (and stays refused where it shares one)."""
    model, at = _fused_rails(parallel=True)
    assert port_power_text(model, at["f1"]) == "V1"
    assert port_power_text(model, at["supply"]) == "24V"


def _lamps_fed(d: fr.Design, feed: Any, *taps: Any) -> None:
    """A 24 V PSU wired to `feed`, and one lamp per tap wired to it and to the PSU's 0 V."""
    with d.group("G", "Group"):
        psu = d.device("T1", "DEMO-PSU-24")
        lamps = [d.device(f"H{k}", "DEMO-LAMP-24") for k in range(1, len(taps) + 1)]
    d.ac_supply("MAINS", 230, psu.input["L"], n=psu.input["N"])
    d.dc_supply("S", psu)
    fr.series(psu.output["+"], feed, wire=_WIRE)
    for tap, lamp in zip(taps, lamps, strict=True):
        fr.series(tap, lamp.lamp[1], wire=_WIRE)
        fr.series(psu.output["-"], lamp.lamp[2], wire=_WIRE)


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
    assert any(i.tag == "XF" for i in items(model).values())
    assert drawn_pages(model)
    symbols = [port_designation(model, s.port) for s in layout_of(model, PowerSymbol).values()]
    assert [p for p in symbols if p.startswith(("-XF", "-T1:+"))] == []
    assert {"-T1:-"} <= set(symbols)


@pytest.mark.rule("G08-POWER")
def test_a_flagged_rail_keeps_its_symbols_at_each_device_pin_whose_terminal_is_bridged() -> None:
    d, cab, run = _bridged_strip("Rail", "XR", "DEMO-TB-2.5", rail=True)
    _lamps_fed(d, run[1].inner, run[1].outer, run[2].outer)
    kinds = _stand_kinds(_bridged_model(d, cab))
    assert {kinds.get("-H1:1"), kinds.get("-H2:1")} == {PowerKind.SUPPLY}, kinds
    assert not [p for p in kinds if p.startswith("-XR")]


def _earthed_motors(*, flagged: bool) -> dict[str, PowerKind]:
    d = fc_design("PE", location="CAB")
    cab = d.location("CAB", "Cabinet")
    bar = d.terminal_strip("XP", "DEMO-TB-2.5", pe="DEMO-TB-PE-2.5").run("PE", 3, bridged=True, rail=flagged)
    m1, m2 = d.device("M1", "DEMO-MOTOR-4KW"), d.device("M2", "DEMO-MOTOR-4KW")
    for k, motor in enumerate((m1, m2), 1):
        fr.series(motor.motor["PE"], bar[k].inner, wire=(GNYE, 2.5))
        fr.earth(motor.motor["PE"], bar[k])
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


@fr.unit("demo-busbar-board", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _busbar_board(u: fr.Design) -> _Pair:
    x, w = (u.device(name, "DEMO-CONN-4P", interface=True) for name in ("X", "W"))
    fr.series(x["2"], w["2"], wire=fr.BUSBAR)
    return _Pair(x, w)


@pytest.mark.rule("G08-POWER")
def test_every_rail_terminal_a_split_group_pin_wires_to_has_a_drawer(tmp_path: Path) -> None:
    """R3718 (KI-1453): a board pin on a busbar with a mated pin keeps its stand when its own wire lands on a flagged rail terminal."""

    @fr.unit("demo-busbar-cab", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
    def cab(c: fr.Design) -> _Pair:
        board = c.add(_busbar_board, "A3")
        fr.mate(c.device(None, "DEMO-CONN-4P", name="plug"), board.x)
        strip = c.terminal_strip("T1", "DEMO-TB-2.5")
        live, zero = strip.run("24V", 2, bridged=True, rail=True), strip.run("0V", 3, bridged=True, rail=True)
        c.dc_supply("0V-SRC", plus=live[1], minus=zero[1], voltage=24, names=("24V", "GND"))
        fr.series(board.w["2"], zero[2], wire=_WIRE)
        return _Pair(board.x, board.w)

    d = fr.design("demo_parts")
    d.add(cab, "CABINET1")
    (tmp_path / "c.md").write_text("# C\n", encoding="utf-8")
    model = built_once(d, fr.document(fr.DocumentPreset.CABINET_SCHEMATIC, "demo-busbar-cab", cover=tmp_path / "c.md")).model
    split = {p for group in power_ends_split(model) for p in group}
    landed = {q for c in drawn_conductors(model) for p, q in (conductor_ends(model, c), conductor_ends(model, c)[::-1]) if p in split}
    rails = {q for q in landed if is_rail_terminal(model, item_of_port(model, q))}
    assert split, power_ends_split(model)
    assert rails
    assert rails <= rail_drawn_by(model).keys()
    assert all(rail_drawn_by(model)[q] for q in rails)


@pytest.mark.rule("G08-POWER")
def test_has_drawn_end_is_a_wired_end_and_not_a_bridge_a_hidden_pe_wire_or_a_bare_pin(tmp_path: Path) -> None:
    """Model-0500: wired true; a bridge-only terminal port, a `hide_pe` PE wire's end and a pin no conductor reaches are false."""
    d, cab, run = _bridged_strip("Ends", "XF", "DEMO-TB-FUSE-2.5-TWIN")
    _lamps_fed(d, run[1].inner, run[1].outer, run[2].outer)
    model = _bridged_model(d, cab)
    ends = {port_designation(model, p): has_drawn_end(model, p) for p in ports(model)}
    assert ends["-H1:1"], ends
    assert not ends["-T1:L"], "no conductor: the supply is declared, not wired"
    assert not ends[port_designation(model, next(p for p in ports(model) if conductors_at_bridge_only(model, p)))]
    shown, hidden = _pe_cabinet(tmp_path / "a").model, _pe_cabinet(tmp_path / "b", hide=True).model
    assert has_drawn_end(shown, _port(shown, "M1", "PE"))
    assert not has_drawn_end(hidden, _port(hidden, "M1", "PE"))


def conductors_at_bridge_only(model: Model, port: Id[Port]) -> bool:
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
    assert hidden_pins(hidden) == stands(hidden).keys() - drawn_stands(hidden).keys()
    assert all(not has_drawn_end(hidden, p) for p in hidden_pins(hidden))
