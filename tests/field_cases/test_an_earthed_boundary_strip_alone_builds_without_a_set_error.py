"""Field case: SET_WITHOUT_PAGE ERROR on a unit of only interface terminal strips, a PE terminal earthed by `fr.earth`.
The bug: the earthed terminals were spares, so the unit had no page and no earth symbol (consumer cases 1 to 3, EARTH-NEVER-SPARE).
Fixed by R5044 (an earthed pin is never spare), R5046 and R5158 (a hidden or earthed PE terminal is neither spare nor unwired)."""

from typing import Any, NamedTuple
lazy from pathlib import Path

import fransys as fr
import pytest
from _model_build_cover import unit_document
from fransys.colours import GNYE

from fransys_model.derive import port_designation
from fransys_model.layout import PowerSymbol, layout_of


class _Io(NamedTuple):
    x1: Any
    x2: Any


def _unit(variant: str) -> Any:
    @fr.unit("box", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
    def build(d: Any) -> _Io:
        if variant == "two-earth-calls":
            x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 3, pe="DEMO-TB-PE-2.5", interface=(1, 2, 3))
            pe1 = x1.run("PE", 1)
            x2 = d.terminal_strip("X2", "DEMO-TB-PE-2.5", 2, interface=(1, 2))
            fr.earth(pe1[1])
            fr.earth(x2[1], x2[2])
        elif variant == "parent-earth":
            x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 2, pe="DEMO-TB-PE-2.5", interface=(1, 2))
            x1.run("PE", 1)
            x2 = d.terminal_strip("X2", "DEMO-TB-PE-2.5", 1, interface=(1,))
        else:
            x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 2, pe="DEMO-TB-PE-2.5", interface=(1, 2))
            pe1 = x1.run("PE", 1)
            x2 = d.terminal_strip("X2", "DEMO-TB-2.5", 1, interface=(1,))
            fr.earth(pe1[1])
        return _Io(x1, x2)

    return build


def _earth_symbols(result: fr.BuildResult) -> list[str]:
    model = result.model
    return sorted(port_designation(model, s.port) for s in layout_of(model, PowerSymbol).values() if s.symbol == "protective-earth")


def _errors(result: fr.BuildResult) -> list[fr.Finding]:
    return [f for f in fr.check(result) if f.severity is fr.Severity.ERROR]


@pytest.mark.rule("G08-POWER")
@pytest.mark.parametrize(
    ("variant", "earthed"),
    [
        ("one-earth", ["-U1-X1:PE:1"]),
        ("two-earth-calls", ["-U1-X1:PE:1", "-U1-X2:1", "-U1-X2:2"]),
        ("parent-earth", ["-U1-X2:1"]),
    ],
)
def test_an_earthed_boundary_strip_builds_alone_and_draws_each_earth_symbol(variant: str, earthed: list[str], tmp_path: Path) -> None:
    d = fr.design("demo_parts")
    u = d.add(_unit(variant), "U1")
    if variant == "parent-earth":
        fr.earth(u.x2[1])
    cover = tmp_path / "cover.md"
    cover.write_text("# Box\n")
    result = fr.build(d, fr.document(fr.DocumentPreset.CABINET_SCHEMATIC, "box", cover=cover))
    assert not _errors(result)
    assert _earth_symbols(result) == earthed
    assert fr.write(result, tmp_path / "out", unit="box")


class _Cab(NamedTuple):
    x1: Any


@pytest.mark.rule("G08-POWER")
@pytest.mark.parametrize("shape", ["wired-devices", "devices-and-board"])
def test_a_pe_terminal_under_earth_draws_its_symbol_beside_wired_devices(shape: str) -> None:
    """Consumer cases 2 and 3: one earthed PE terminal in a unit with wired devices, or beside two earthed motor pins."""

    @fr.unit("cab", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
    def cab(u: Any) -> _Cab:
        x1 = u.terminal_strip("X1", "DEMO-TB-2.5", pe="DEMO-TB-PE-2.5")
        pe = x1.run("PE", 1)
        if shape == "wired-devices":
            g1 = u.device("G1", "DEMO-PSU-24-PE")
            h1 = u.device("H1", "DEMO-LAMP-24")
            fr.series(g1.output["+"], h1.lamp, g1.output["-"], wire=(GNYE, 0.5))
            fr.earth(pe[1], g1.input["PE"])
        else:
            for name in ("M1", "M2"):
                fr.earth(u.device(name, "DEMO-MOTOR-4KW").motor["PE"])
            fr.earth(pe[1])
        return _Cab(x1)

    d = fr.design("demo_parts")
    result = fr.build(d, unit_document(d.add(cab, "U1")))
    assert not _errors(result)
    assert "-U1-X1:PE:1" in _earth_symbols(result)
    assert len(_earth_symbols(result)) == (2 if shape == "wired-devices" else 3)


@pytest.mark.rule("G08-POWER")
def test_a_wired_or_earthed_pe_terminal_under_hide_pe_gets_no_finding(tmp_path: Path) -> None:
    toml = tmp_path / "fransys.toml"
    toml.write_text("[export]\nhide_pe = true\n")
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    pe = d.terminal_strip("PE", "DEMO-TB-PE-2.5", 4)
    m1 = d.device("M1", "DEMO-MOTOR-4KW")
    w1 = d.cable("W1", "DEMO-CBL-4G1.5")
    w1.core(GNYE, pe[1].outer, m1.motor.PE)
    fr.series(pe[1].inner, pe[2].inner, wire=(GNYE, 1.5))
    fr.earth(pe[1], pe[3])
    result = fr.build(d, unit_document(cab), settings=fr.settings(toml))
    found = [f.message for f in result.findings if "M1" not in f.message and "W1" not in f.message]  # every code that can name PE
    assert found == ["item -PE has no part: its functions are not checked", "1 spare terminals are in the terminal list, not drawn: strips PE"]
