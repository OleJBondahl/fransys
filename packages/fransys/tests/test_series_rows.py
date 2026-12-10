"""SERIES-GAPS rows: split branch A4, unit scope A5, refusals A6, AC control A8, DC power A9."""

from typing import NamedTuple

import fransys as fr
import pytest
from _expected_codes import expect_codes
from _factory import built
from fransys.colours import BK, BN, BU, GNYE, RD, WH

from fransys_model.kernel import Severity

_HOUSE = {fr.DC_SUPPLY: (RD, 0.75), fr.DC_CONTROL: (WH, 0.75), fr.DC_GROUND: (BK, 0.75)}


def _rows(d) -> dict[frozenset[str], tuple[str, float]]:
    """Each wire's (colour, size) by its two printed ends."""
    found = fr.derive.wire_rows(built(d).model)
    return {frozenset((r.from_, r.to)): (r.colour, float(r.cross_section_mm2)) for r in found}


def _wire(rows: dict[frozenset[str], tuple[str, float]], a: str, b: str) -> tuple[str, float]:
    row: tuple[str, float] = rows[frozenset((a, b))]
    return row


def test_a_split_branch_starts_on_a_control_net_and_takes_control_rows() -> None:
    d = fr.design("demo_parts", wiring=_HOUSE)
    dc = d.dc_supply("24VDC", d.device("G1", "DEMO-PSU-24"))
    s1, s2 = d.device("S1", "DEMO-CTR-BLOCK-1NO1NC"), d.device("S2", "DEMO-CTR-BLOCK-1NO1NC")
    k2, k3, k4 = (d.device(f"K{n}", "DEMO-CTR-3P-24") for n in (2, 3, 4))
    fr.series(dc.plus, s1.brk, s2.make, k2.coil, dc.minus)
    fr.series(s1.brk, k3.aux, k4.aux, k2.coil, wire=0.5)
    rows = _rows(d)
    assert _wire(rows, "-S1:62", "-K3:13") == (RD, 0.5)  # WM1: the NC at rest carries the 24 V rail
    assert _wire(rows, "-K3:14", "-K4:13") == (WH, 0.5)
    assert _wire(rows, "-K4:14", "-K2:A1") == (WH, 0.5)


def test_a_series_that_reaches_no_supply_takes_the_other_row_and_no_error() -> None:
    d = fr.design("demo_parts")
    k3, k4 = d.device("K3", "DEMO-CTR-3P-24"), d.device("K4", "DEMO-CTR-3P-24")
    fr.series(k3.aux, k4.aux, wire=0.5)
    fr.series(k4.aux["14"], k3.aux["13"], wire=(BK, 0.5))
    result = built(d)
    assert "WIRE_ROW_UNRESOLVED" not in {f.code for f in result.findings}  # WM1: OTHER is the residue
    assert {(r.colour, float(r.cross_section_mm2)) for r in fr.derive.wire_rows(result.model)} == {(WH, 0.5), (BK, 0.5)}


class _Io(NamedTuple):
    """No boundary."""


def _unit_rows() -> dict[frozenset[str], tuple[str, float]]:
    @fr.unit(
        "cab",
        revision=1,
        interface_version=1,
        date="2026-10-14",
        text="First",
        by="XX",
        title="Cabinet",
        number="C-1",
    )
    def cab(c):
        dc = c.dc_supply("24VDC", c.device("G1", "DEMO-PSU-24"))
        s1, k1 = c.device("S1", "DEMO-CTR-BLOCK-1NO1NC"), c.device("K1", "DEMO-CTR-3P-24")
        fr.series(dc.plus, s1.make, k1.coil, dc.minus, wire=0.75)
        return _Io()

    d = fr.design("demo_parts", wiring={fr.DC_SUPPLY: BN, fr.DC_CONTROL: BU, fr.DC_GROUND: BU})
    d.add(cab, "U1")
    return _rows(d)


def test_a_unit_with_no_wiring_draws_the_default_not_its_parents_rows() -> None:
    rows = _unit_rows()
    assert {colour for colour, _ in rows.values()} == {RD, WH, BK}  # WM1 colours, not the parent's BN and BU


def test_a_control_series_with_no_size_takes_half_a_square_millimetre() -> None:
    d = fr.design("demo_parts")
    dc = d.dc_supply("24VDC", d.device("G1", "DEMO-PSU-24"))
    s1, k1 = d.device("S1", "DEMO-CTR-BLOCK-1NO1NC"), d.device("K1", "DEMO-CTR-3P-24")
    fr.series(dc.plus, s1.make, k1.coil, dc.minus)
    assert {size for _, size in _rows(d).values()} == {0.5}


def test_a_power_series_with_no_size_is_refused_at_build_with_the_fix_wire() -> None:
    d = fr.design("demo_parts")
    dc = d.dc_supply("24VDC", d.device("G1", "DEMO-PSU-24"))
    s1, e1 = d.device("S1", "DEMO-SWITCH-DC-2P"), d.device("E1", "DEMO-HEATER-24")
    fr.series(dc, s1.main, e1.load)
    result = fr.build(d)
    expect_codes(result, "WIRE_ROW_UNRESOLVED")
    assert "wire=" in next(f for f in result.findings if f.code == "WIRE_ROW_UNRESOLVED").message


def test_a_wiring_key_that_is_not_a_row_raises_and_names_the_rows() -> None:
    with pytest.raises(fr.AuthorError, match=r"fr.DC_SUPPLY, fr.AC_L1"):
        fr.design("demo_parts", wiring={"24V": RD})  # ty: ignore[invalid-argument-type] -- the test plants a wrong key


def test_a_table_on_the_series_replaces_only_its_rows() -> None:
    d = fr.design("demo_parts", wiring=_HOUSE)
    dc = d.dc_supply("24VDC", d.device("G1", "DEMO-PSU-24"))
    s1, k1 = d.device("S1", "DEMO-CTR-BLOCK-1NO1NC"), d.device("K1", "DEMO-CTR-3P-24")
    fr.series(dc.plus, s1.make, k1.coil, dc.minus, wire={fr.DC_CONTROL: (BN, 1.0)})
    rows = _rows(d)
    assert _wire(rows, "-G1:+", "-S1:53") == (RD, 0.75)
    assert _wire(rows, "-S1:54", "-K1:A1") == (BN, 1.0)
    assert _wire(rows, "-K1:A2", "-G1:-") == (BK, 0.75)


def test_an_ac_control_path_takes_the_rail_rows_at_its_ends_and_control_between() -> None:
    d = fr.design("demo_parts")
    x0 = d.terminal_strip("X2", "DEMO-TB-2.5")
    ac = d.ac_supply("230V", "230", x0[1], n=x0[2])
    s1, k2 = d.device("S1", "DEMO-CTR-BLOCK-1NO1NC"), d.device("K2", "DEMO-CTR-3P-24")
    fr.series(ac.L1, s1.make, k2.coil, ac.N, wire=0.75)
    rows = _rows(d)
    assert _wire(rows, "-X2:1", "-S1:53") == (BN, 0.75)  # AC_L1 (WM1: BN)
    assert _wire(rows, "-K2:A1", "-S1:54") == (WH, 0.75)  # AC_CONTROL (WM1: WH)
    assert _wire(rows, "-K2:A2", "-X2:2") == (BU, 0.75)  # AC_N


def test_a_dc_power_path_keeps_supply_and_ground_rows_on_every_wire() -> None:
    d = fr.design("demo_parts", wiring={fr.DC_SUPPLY: RD, fr.DC_GROUND: BK})
    dc = d.dc_supply("24VDC", d.device("G1", "DEMO-PSU-24"))
    s1, e1 = d.device("S1", "DEMO-SWITCH-DC-2P"), d.device("E1", "DEMO-HEATER-24")
    fr.series(dc, s1.main, e1.load, wire=2.5)
    rows = _rows(d)
    assert _wire(rows, "-G1:+", "-S1:1") == (RD, 2.5)
    assert _wire(rows, "-S1:2", "-E1:+") == (RD, 2.5)
    assert _wire(rows, "-G1:-", "-S1:3") == (BK, 2.5)
    assert _wire(rows, "-S1:4", "-E1:-") == (BK, 2.5)


def test_a_whole_spec_wire_ignores_the_rows() -> None:
    d = fr.design("demo_parts", wiring=_HOUSE)
    dc = d.dc_supply("24VDC", d.device("G1", "DEMO-PSU-24"))
    s1, k1 = d.device("S1", "DEMO-CTR-BLOCK-1NO1NC"), d.device("K1", "DEMO-CTR-3P-24")
    fr.series(dc.plus, s1.make, k1.coil, dc.minus, wire=(BU, 1.5))
    assert set(_rows(d).values()) == {(BU, 1.5)}


@pytest.mark.parametrize("size", [0, -1])
def test_a_size_that_is_not_positive_raises(size) -> None:
    d = fr.design("demo_parts")
    dc = d.dc_supply("24VDC", d.device("G1", "DEMO-PSU-24"))
    k1 = d.device("K1", "DEMO-CTR-3P-24")
    with pytest.raises(fr.AuthorError, match="positive cross-section"):
        fr.series(dc.plus, k1.coil, dc.minus, wire=size)


def test_a_single_phase_power_path_is_l1_and_n_through_a_two_pole_switch() -> None:
    d = fr.design("demo_parts", wiring={fr.AC_L1: BN, fr.AC_N: BU})
    x0 = d.terminal_strip("X2", "DEMO-TB-2.5")
    ac = d.ac_supply("230V", "230", x0[1], n=x0[2])
    s1, e1 = d.device("S1", "DEMO-SWITCH-DC-2P"), d.device("E1", "DEMO-HEATER-24")
    fr.series(ac, s1.main, e1.load, wire=1.5)
    rows = _rows(d)
    assert _wire(rows, "-X2:1", "-S1:1") == (BN, 1.5)
    assert _wire(rows, "-X2:2", "-S1:3") == (BU, 1.5)
    assert _wire(rows, "-S1:2", "-E1:+") == (BN, 1.5)
    assert _wire(rows, "-S1:4", "-E1:-") == (BU, 1.5)  # the second pole stays N, not L2


def _dol(d, ac) -> None:
    q0, q1 = d.device("Q2", "DEMO-MCB-3P"), d.device("Q1", "DEMO-CTR-3P-24")
    f1, m1 = d.device("F1", "DEMO-OVERLOAD-3P"), d.device("M1", "DEMO-MOTOR-4KW")
    x1 = d.terminal_strip("X1", "DEMO-TB-2.5", pe="DEMO-TB-PE-2.5")
    w1 = d.cable("W1", "DEMO-CBL-4G1.5")
    fr.series(ac, q0.element, q1.main, f1.main, x1, w1, m1, wire=2.5)


def test_a_supply_with_n_feeds_a_three_pole_path_and_no_wire_lands_on_n() -> None:
    d = fr.design("demo_parts", wiring={fr.AC_L1: BN, fr.AC_L2: BK, fr.AC_L3: RD, fr.AC_N: BU})
    x0 = d.terminal_strip("X2", "DEMO-TB-2.5")
    ac = d.ac_supply("400V", "230", x0[1], x0[2], x0[3], n=x0[4])
    _dol(d, ac)
    rows = _rows(d)
    assert _wire(rows, "-X2:1", "-Q2:1") == (BN, 2.5)
    assert _wire(rows, "-X2:2", "-Q2:3") == (BK, 2.5)
    assert _wire(rows, "-X2:3", "-Q2:5") == (RD, 2.5)
    assert not [k for k in rows if "-X2:4" in k]


def test_a_four_pole_first_element_on_a_supply_with_n_wires_n() -> None:
    d = fr.design("demo_parts", wiring={fr.AC_L1: BN, fr.AC_L2: BK, fr.AC_L3: RD, fr.AC_N: BU})
    x0 = d.terminal_strip("X2", "DEMO-TB-2.5")
    ac = d.ac_supply("400V", "230", x0[1], x0[2], x0[3], n=x0[4])
    q0, x1 = d.device("Q2", "DEMO-CO-4P-24"), d.terminal_strip("X1", "DEMO-TB-2.5")
    fr.series(ac, q0.co.make, x1, wire=2.5)
    rows = _rows(d)
    assert _wire(rows, "-X2:4", "-Q2:41") == (BU, 2.5)


def test_a_two_pole_first_element_on_a_three_phase_supply_with_n_names_both_counts() -> None:
    d = fr.design("demo_parts")
    x0 = d.terminal_strip("X2", "DEMO-TB-2.5")
    ac = d.ac_supply("400V", "230", x0[1], x0[2], x0[3], n=x0[4])
    s1, e1 = d.device("S1", "DEMO-SWITCH-DC-2P"), d.device("E1", "DEMO-HEATER-24")
    with pytest.raises(fr.AuthorError, match=r"S1 has 2 poles, the path from 400V carries 3 .* or 4 .*fr\.series"):
        fr.series(ac, s1.main, e1.load, wire=1.5)


def _dc_with_k1_k2(wiring=_HOUSE):
    d = fr.design("demo_parts", wiring=wiring)
    dc = d.dc_supply("24VDC", d.device("G1", "DEMO-PSU-24"))
    s1, k1 = d.device("S1", "DEMO-CTR-BLOCK-1NO1NC"), d.device("K1", "DEMO-CTR-3P-24")
    return d, dc, s1, k1, d.device("K2", "DEMO-CTR-3P-24")


def test_a_detail_wire_by_size_takes_the_row_an_earlier_series_gave_its_ports() -> None:
    d, dc, s1, k1, k2 = _dc_with_k1_k2()
    fr.series(dc.plus, s1.make, k1.coil, dc.minus, wire=0.75)
    fr.series(k1.coil["A2"], k2.coil["A1"], wire=0.5)
    fr.series(k2.coil["A2"], dc.minus.pin, wire=0.75)
    assert _wire(_rows(d), "-K1:A2", "-K2:A1") == (BK, 0.5)


def test_a_detail_wire_with_a_row_table_takes_that_rows_colour_and_size() -> None:
    d, dc, s1, k1, k2 = _dc_with_k1_k2()
    fr.series(dc.plus, s1.make, k1.coil, dc.minus, wire=0.75)
    fr.series(k1.coil["A2"], k2.coil["A1"], wire={fr.DC_GROUND: (BN, 1.0)})
    fr.series(k2.coil["A2"], dc.minus.pin, wire=0.75)
    assert _wire(_rows(d), "-K1:A2", "-K2:A1") == (BN, 1.0)


def test_a_detail_wire_by_size_with_no_row_on_either_end_takes_the_other_row() -> None:
    d = fr.design("demo_parts", wiring=_HOUSE)
    k1, k2 = d.device("K1", "DEMO-CTR-3P-24"), d.device("K2", "DEMO-CTR-3P-24")
    fr.series(k1.coil["A1"], k2.coil["A1"], wire=0.75)
    fr.series(k2.coil["A2"], k1.coil["A2"], wire=(BK, 0.75))
    result = built(d)
    assert "WIRE_ROW_UNRESOLVED" not in {f.code for f in result.findings}
    assert _wire(_rows(d), "-K1:A1", "-K2:A1") == (WH, 0.75)  # WM1: OTHER is WH


def test_a_supplied_series_through_a_cable_gives_cable_rows_and_no_wire_row_on_the_cable_span() -> None:
    d = fr.design("demo_parts")
    x0 = d.terminal_strip("X0", "DEMO-TB-2.5")
    ac = d.ac_supply("400V", "230", x0[1], x0[2], x0[3], n=x0[4])
    x1 = d.terminal_strip("X1", "DEMO-TB-2.5", pe="DEMO-TB-PE-2.5")
    pe = x1.run("PE", 2, bridged=True)
    m1, w1 = d.device("M1", "DEMO-MOTOR-4KW"), d.cable("W1", "DEMO-CBL-4G1.5")
    w1.core(GNYE, m1.motor["PE"], pe[1])
    fr.earth(m1.motor["PE"], pe[1])
    fr.series(ac, x1, w1, m1.motor, wire=2.5)
    result = built(d)
    assert not [f for f in result.findings if f.severity is Severity.ERROR]
    assert not {"FUNCTION_HALF_CONNECTED", "PE_CORE_WITHOUT_SERIES"} & {f.code for f in result.findings}
    (cable,) = fr.derive.cable_items(result.model)
    cores = [(c.colour, c.end_a_designation, c.end_b_designation) for c in fr.derive.cable_rows(result.model, cable)]
    assert cores == [("BN", "-M1:U", "-X1:1"), ("BK", "-M1:V", "-X1:2"), ("GY", "-M1:W", "-X1:3"), ("GNYE", "-M1:PE", "-X1:PE:1")]
    wire_ends = {end for r in fr.derive.wire_rows(result.model) for end in (r.from_, r.to)}
    assert wire_ends == {f"-X0:{n}" for n in (1, 2, 3)} | {f"-X1:{n}" for n in (1, 2, 3)}


def test_a_wiring_table_value_that_is_a_bare_number_raises_and_shows_the_pair_form() -> None:
    expected = (
        r"row AC_L1 value 0\.75 is a bare number, a size; "
        r'give \(colour, size\) such as \("BK", 0\.75\)'
    )
    with pytest.raises(fr.AuthorError, match=expected):
        fr.design("demo_parts", wiring={fr.AC_L1: 0.75})  # ty: ignore[invalid-argument-type] -- plants a bare number


def test_a_series_starting_on_a_net_a_detail_wire_touched_takes_that_rows_control_path() -> None:
    d, dc, s1, k1, k2 = _dc_with_k1_k2()
    k3 = d.device("K3", "DEMO-CTR-3P-24")
    fr.series(dc.plus, s1.make, k1.coil, dc.minus, wire=0.75)
    fr.series(k1.coil["A2"], k2.coil["A1"], wire=0.5)
    fr.series(k2.coil, k3.aux, dc.minus, wire=0.5)  # starts on K2 A1, which the detail wire gave DC_GROUND
    assert _wire(_rows(d), "-K2:A2", "-K3:13") == (WH, 0.5)  # the control row of DC_GROUND


def test_a_detail_wire_to_a_rail_pin_with_no_given_row_takes_the_rails_row_at_build_end() -> None:
    d, dc, _s1, k1, _k2 = _dc_with_k1_k2()
    fr.series(k1.coil["A2"], dc.minus.pin, wire=0.75)
    fr.series(k1.coil["A1"], dc.plus.pin, wire=0.75)
    assert _wire(_rows(d), "-K1:A2", "-G1:-") == (BK, 0.75)
