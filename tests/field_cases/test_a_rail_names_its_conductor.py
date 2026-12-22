"""Field case: `rail=` names the conductor (R5143, RAIL-CONDUCTOR): the drawing prints what was declared.
A 24 V run behind a fuse, whose net no supply declares, and an RCD group's N bar flagged `rail=fr.N` each draw their symbols."""

lazy from collections.abc import Callable
lazy from pathlib import Path

import fransys as fr
import pytest
from _drawn_pages import printed_by
from _expected_codes import expect_codes
from _factory import built as built_once
from _field_designs import assert_every_connection_drawn
from _model_build_cover import cabinet_document
from fransys.colours import BU, GNYE

from fransys_model.derive.printed_power import port_power_text
from fransys_model.layout import PowerSymbol, layout_of

_TB = "DEMO-TB-2.5"


def _lamps_on(rail: fr.elecdef.ConductorMark | None, label: str) -> fr.BuildResult:
    """Three lamps fed by the run `label` behind a fused terminal and returned on a second strip."""
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    with d.group("G", "Group"):
        fused = d.terminal_strip("X1", "DEMO-TB-FUSE-2.5", 1)
        bar = d.terminal_strip("X2", _TB, 4).run(label, 4, bridged=True, rail=rail)
        back = d.terminal_strip("X3", _TB, 4).run("RET", 4)
        fr.series(fused[1].outer, bar[1].outer, wire=(BU, 1.5))
        for n in (2, 3, 4):
            lamp = d.device(f"P{n}", "DEMO-LAMP-24").lamp
            fr.series(bar[n].inner, lamp, back[n].inner, wire=(BU, 0.5))
    return built_once(d, cabinet_document(cab))


def _printed(result: fr.BuildResult) -> list[tuple[str, str | None]]:
    found = layout_of(result.model, PowerSymbol).values()
    return sorted((s.symbol, port_power_text(result.model, s.port)) for s in found)


def _neutrals_on_an_rcd_group() -> fr.BuildResult:
    """A four-pole RCD feeds three outgoing circuits: its phases on field terminals, its neutral through an N bar."""
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    with d.group("G", "Group"):
        feed = d.terminal_strip("X1", _TB, 4).run("IN", 4)
        rcd = d.device("F1", "DEMO-RCD-4P-40-30").element
        n_bar = d.terminal_strip("X2", _TB, 4).run("N", 4, bridged=True, rail=fr.N)
        out = d.terminal_strip("X3", _TB, 6).run("OUT", 6)
        for n, (line, load) in enumerate((("1", "2"), ("3", "4"), ("5", "6")), start=1):
            fr.series(feed[n].inner, getattr(rcd, line), wire=(BU, 1.5))
            fr.series(getattr(rcd, load), out[n].inner, wire=(BU, 1.5))
            fr.series(n_bar[n + 1].inner, out[n + 3].inner, wire=(BU, 1.5))
        fr.series(feed[4].inner, rcd.N1, wire=(BU, 1.5))
        fr.series(rcd.N2, n_bar[1].inner, wire=(BU, 1.5))
    return built_once(d, cabinet_document(cab))


@pytest.mark.rule("G08-POWER")
@pytest.mark.parametrize(
    ("build", "label"),
    [(lambda: _lamps_on(fr.L_PLUS, "24V"), "24V"), (_neutrals_on_an_rcd_group, "N")],
    ids=["l-plus", "n"],
)
def test_a_declared_rail_draws_a_supply_symbol_printing_its_run_name(build: Callable[[], fr.BuildResult], label: str) -> None:
    """Can-fail: dropping the mark from `_MARK_KINDS`, or the rail branch of `_piece_kind`, draws no symbol."""
    result = build()
    assert [f.code for f in fr.check(result) if f.severity is fr.Severity.ERROR] == []
    assert_every_connection_drawn(result)
    assert _printed(result) == [("power-supply", label)] * 4  # one per pin wired to the bar


def _two_bonded_supply_rails() -> fr.BuildResult:
    """An L+ strip bonded to a 24 V run: each strip feeds its own lamp from its own terminal."""
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    with d.group("G", "Group"):
        first = d.terminal_strip("X1", _TB, 3).run("L+", 3, bridged=True, rail=fr.L_PLUS)
        second = d.terminal_strip("X2", _TB, 3).run("24V", 3, bridged=True, rail=fr.L_PLUS)
        zero = d.terminal_strip("X3", _TB, 3).run("0V", 3, bridged=True, rail=fr.M)
        fr.series(first[3].inner, second[1].inner, wire=(BU, 1.5))
        for n, bar in ((1, first), (2, second)):
            lamp = d.device(f"P{n}", "DEMO-LAMP-24").lamp
            fr.series(bar[2].inner, lamp, zero[n].inner, wire=(BU, 0.5))
    return built_once(d, cabinet_document(cab))


def _m_rail_bonded_to_pe(settings: fr.Settings | None = None) -> fr.BuildResult:
    """An M strip bonded to the PE strip: the lamps return to M, the power supply's PE goes to PE."""
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    with d.group("G", "Group"):
        plus = d.terminal_strip("X1", _TB, 3).run("24V", 3, bridged=True, rail=fr.L_PLUS)
        zero = d.terminal_strip("X2", _TB, 3).run("M", 3, bridged=True, rail=fr.M)
        pe = d.terminal_strip("X3", _TB, pe="DEMO-TB-PE-2.5").run("PE", 2, bridged=True, rail=fr.PE)
        fr.earth(pe[1])
        fr.series(zero[1].inner, pe[2].inner, wire=(GNYE, 1.5))
        psu = d.device("T1", "DEMO-PSU-24-PE")
        fr.series(psu.input.PE, pe[1].inner, wire=(GNYE, 1.5))
        for n in (2, 3):
            lamp = d.device(f"P{n}", "DEMO-LAMP-24").lamp
            fr.series(plus[n].inner, lamp, zero[n].inner, wire=(BU, 0.5))
    return built_once(d, cabinet_document(cab), settings=settings)


@pytest.mark.rule("G08-POWER")
def test_two_bonded_rails_each_print_their_own_name_at_their_own_terminal() -> None:
    """Can-fail (R5180): a name keyed on the physical net prints one rail's name at both."""
    result = _two_bonded_supply_rails()
    assert [f.code for f in fr.check(result) if f.severity is fr.Severity.ERROR] == []
    assert_every_connection_drawn(result)
    assert {text for symbol, text in _printed(result) if symbol == "power-supply"} == {"L+", "24V"}


@pytest.mark.rule("G08-POWER")
def test_an_m_rail_bonded_to_pe_draws_m_at_m_and_pe_at_pe() -> None:
    """Can-fail (R5180): a PE net overriding the flag draws the earth symbol on the M terminals."""
    result = _m_rail_bonded_to_pe()
    assert [f.code for f in fr.check(result) if f.severity is fr.Severity.ERROR] == []
    assert_every_connection_drawn(result)
    assert printed_by(result.model, "ground") == [("M",), ("M",)]
    assert printed_by(result.model, "protective-earth") == [("PE",)]


@pytest.mark.rule("G08-POWER")
def test_hide_pe_keeps_the_returns_of_an_m_rail_bonded_to_pe(tmp_path: Path) -> None:
    """Can-fail (R5196): an end counts as PE by its net alone, so the lamps' returns to the M strip leave the sheets."""
    toml = tmp_path / "hide.toml"
    toml.write_text("[export]\nhide_pe = true\n")
    result = _m_rail_bonded_to_pe(fr.settings(toml))
    assert_every_connection_drawn(result)
    assert _printed(result).count(("ground", "M")) == 2  # one per lamp return pin


def test_a_bool_rail_is_refused_at_the_call() -> None:
    """Can-fail: accepting a bool as a mark builds instead of raising."""
    with pytest.raises(TypeError, match=r"rail= takes a conductor mark such as fr.L_PLUS, not True"):
        _lamps_on(rail=True, label="24V")  # ty: ignore[invalid-argument-type] -- the refused spelling, under test


@pytest.mark.rule("G08-POWER")
def test_two_unjoined_rails_printing_one_name_in_one_cabinet_are_one_finding() -> None:
    """Can-fail (RC4): an identity keyed on the rail group, not on the printed name, files nothing."""
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    with d.group("G", "Group"):
        supply = d.terminal_strip("X1", _TB, 2).run("PSU", 2, bridged=True)
        fuses = d.terminal_strip("X2", "DEMO-TB-FUSE-2.5", 2)
        zero = d.terminal_strip("X5", _TB, 2).run("0V", 2, bridged=True, rail=fr.M)
        for n, strip in ((1, "X3"), (2, "X4")):
            bar = d.terminal_strip(strip, _TB, 2).run("24V", 2, bridged=True, rail=fr.L_PLUS)
            lamp = d.device(f"P{n}", "DEMO-LAMP-24").lamp
            fr.series(supply[n].inner, fuses[n].inner, wire=(BU, 1.5))
            fr.series(fuses[n].outer, bar[1].inner, wire=(BU, 1.5))
            fr.series(bar[2].inner, lamp, zero[n].inner, wire=(BU, 0.5))
    result = built_once(d, cabinet_document(cab))
    expect_codes(result, "RAIL_IDENTITY_SHARED")  # one fault, one finding: the rail finding alone, no DRAWING_SHORTS_NODES (designer R5398)
    assert [f.code for f in result.findings].count("RAIL_IDENTITY_SHARED") == 1
    assert "DRAWING_SHORTS_NODES" not in {f.code for f in result.findings}
