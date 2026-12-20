"""Field case: d.earth with a PE strip terminal draws the terminal with its wire and no earth symbol on it, unless the strip is flagged.
The bug: the terminal's two sides were read as a stand on the PE net, so an unflagged terminal drew earth symbols instead of its wire.
Fixed by EARTH-ONE-SYMBOL (R4001): the strip's rail flag decides; d.earth draws one symbol only on a pin that ends no conductor (R4002)."""

from typing import Any, NamedTuple

import fransys as fr
import pytest
from _drawn_pages import printed_by
from _field_designs import fc_design
from _model_build_cover import unit_document
from fransys.colours import GNYE
from fransys_el import lay_out_core

from fransys_model.derive import port_designation, power_identity
from fransys_model.layout import PowerSymbol, layout_of
from fransys_model.vocab import PowerKind


class _Io(NamedTuple):
    X1: fr.TerminalStrip


def _cab(*, flagged: bool, run_name: str = "PE", wired: bool = True) -> Any:
    @fr.unit("demo-cab", revision=1, interface_version=1, date="2026-11-06", text="first", by="AB")
    def cab(u: fr.Design) -> _Io:
        x1 = u.terminal_strip("X1", "DEMO-TB-2.5", pe="DEMO-TB-PE-2.5")
        pe = x1.run(run_name, 2 if flagged else 1, bridged=flagged, rail=fr.PE if flagged else None)
        m1 = u.device("M1", "DEMO-MOTOR-4KW")
        if wired:
            fr.series(m1.motor["PE"], pe[1].inner, wire=(GNYE, 2.5))
        fr.earth(m1.motor["PE"])
        return _Io(x1)

    return cab


def _build(monkeypatch: pytest.MonkeyPatch, *, flagged: bool, run_name: str = "PE", wired: bool = True) -> tuple[fr.BuildResult, list[Any]]:
    caught: list[Any] = []
    original = lay_out_core.drawn_netlist
    monkeypatch.setattr(lay_out_core, "drawn_netlist", lambda *a: caught.append(a) or original(*a))
    d = fc_design("PE", location="CAB", date="2026-11-06")
    d.location("CAB", "Cabinet")
    return fr.build(d, unit_document(d.add(_cab(flagged=flagged, run_name=run_name, wired=wired), "U1", location=None))), caught


def _earthed(result: fr.BuildResult) -> list[str]:
    model = result.model
    symbols = layout_of(model, PowerSymbol).values()
    return [port_designation(model, s.port) for s in symbols if s.symbol == "protective-earth"]


def _joined(caught: list[Any]) -> list[set[str]]:
    """The designations of the ports each drawn wire run joins (the drawn netlist reader)."""
    model, kit, drawings, links, library = caught[-1]
    net = lay_out_core.drawn_netlist(model, kit, drawings, links, library)
    runs: list[set[str]] = []
    for part in net.pages.values():
        at = {xy: port_designation(model, net.ids[port]) for port, xy in part.ports.items()}
        comps: list[set[Any]] = []
        for edge in map(set, part.graph.edges):
            merged = edge.union(*(c for c in comps if c & edge))
            comps = [c for c in comps if not c & edge] + [merged]
        runs += [{at[xy] for xy in comp if xy in at} for comp in comps]
    return runs


@pytest.mark.rule("G08-POWER")
def test_an_unflagged_pe_terminal_draws_its_wire_and_no_earth_symbol(monkeypatch: pytest.MonkeyPatch) -> None:
    result, caught = _build(monkeypatch, flagged=False)
    assert _earthed(result) == []
    assert any({"-U1-M1:PE", "-U1-X1:PE:1"} <= run for run in _joined(caught))


@pytest.mark.rule("G08-POWER")
def test_a_flagged_pe_strip_draws_its_symbols_as_any_rail(monkeypatch: pytest.MonkeyPatch) -> None:
    result, _ = _build(monkeypatch, flagged=True)
    assert "-U1-M1:PE" in _earthed(result)
    assert not [p for p in _earthed(result) if "-X1" in p]


@pytest.mark.rule("G08-POWER")
@pytest.mark.parametrize("run_name", ["PE", "EARTH"])
def test_the_motor_pe_on_a_flagged_rail_draws_one_symbol_that_prints_its_run_name(monkeypatch: pytest.MonkeyPatch, run_name: str) -> None:
    """KI-1471 witness (R5523, R5530): one PE symbol at -M1:PE that prints the run name, read from the page."""
    result, _ = _build(monkeypatch, flagged=True, run_name=run_name)
    assert _earthed(result) == ["-U1-M1:PE"]
    assert printed_by(result.model, "protective-earth") == [(run_name,)]
    (earth,) = layout_of(result.model, PowerSymbol).values()
    assert power_identity(result.model, earth.port, PowerKind.PE, run_name) == run_name  # R5651: the rail's run name is its join class


@pytest.mark.rule("G08-POWER")
def test_an_earth_symbol_off_any_rail_prints_none(monkeypatch: pytest.MonkeyPatch) -> None:
    """R3818 Q2, R5530 item 2: d.earth on a pin no conductor ends draws one earth symbol, and the page shows it with no text."""
    result, _ = _build(monkeypatch, flagged=False, wired=False)
    assert _earthed(result) == ["-U1-M1:PE"]
    assert printed_by(result.model, "protective-earth") == [()]
