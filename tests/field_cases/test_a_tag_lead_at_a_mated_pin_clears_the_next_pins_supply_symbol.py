"""Field case: a plug mated to a board connector is fed from a bridged supply terminal, its next pin at a supply symbol.
The tag stepped out past that symbol, its lead crossed it and the router dropped the lead (CONNECTION_NOT_DRAWN). R6790."""

from typing import TYPE_CHECKING, NamedTuple

import fransys as fr
import pytest
from _expected_codes import expect_codes
from _model_build_cover import unit_document
from fransys.colours import BK, RD, WH

if TYPE_CHECKING:
    from pathlib import Path

_PART = (
    'schema = 2\n\n[part]\nmpn = "PLANT-CPU"\nmanufacturer = "Plant"\ndescription = "Planted two-supply module"\n'
    'category = "plc_module"\nclass_code = "K"\n\n'
    '[[function]]\nname = "supply_a"\nkind = "load"\nports = [{ name = "A24V", role = "generic" }, { name = "AGND", role = "generic" }]\n\n'
    '[[function]]\nname = "supply_b"\nkind = "supply"\nenergy = "in"\n'
    'ports = [{ name = "B24V", role = "generic" }, { name = "BGND", role = "generic" }]\n'
)


class _Board(NamedTuple):
    j1: fr.Device
    j2: fr.Device


class _Box(NamedTuple):
    pass


def _unit(name: str, body):
    return fr.unit(f"demo-lead-{name}", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")(body)


def _board(u: fr.Design) -> _Board:
    u.layout.profile(hide_unused_pins=True)
    pcb = u.device(None, "DEMO-PCB-IO", name="board")
    j1, j2 = (u.device(tag, "DEMO-HSG-4M", parent=pcb, interface=True) for tag in ("J1", "J2"))
    fr.series(j1.x1[2], j2.x1[3], wire=fr.BUSBAR)
    return _Board(j1, j2)


def _feed(plus, minus, a, b) -> None:
    fr.series(plus, a, wire=(RD, 0.5))
    fr.series(b, minus, wire=(BK, 0.5))


def _box(u: fr.Design) -> _Box:
    u.layout.profile(hide_unused_pins=True)
    with u.group("SUP", "Supply"):
        strip = u.terminal_strip("X1", "DEMO-TB-2.5", description="24 V")
        plus, minus = strip.run("24V", 5, bridged=True), strip.run("GND", 8, bridged=True)
        psu, breaker = u.device("T1", "DEMO-PSU-24"), u.device("F1", "DEMO-MCB-C6")
    pos, neg = getattr(psu.output, "+"), getattr(psu.output, "-")
    fr.series(neg, minus, wire=(BK, 4))
    fr.series(pos, breaker.element[1], wire=(RD, 2.5))
    fr.series(breaker.element[2], plus, wire=(RD, 2.5))
    u.dc_supply("24V", psu.output, plus=pos, minus=neg, names=("24V", "GND"))
    with u.group("CPU", "Controller"):
        cpu = u.device("K1", "PLANT-CPU")
    _feed(plus, minus, cpu.supply_a.A24V, cpu.supply_a.AGND)
    _feed(plus, minus, cpu.supply_b.B24V, cpu.supply_b.BGND)
    with u.group("BUS", "Bus"):
        bus = u.terminal_strip("X2", "DEMO-TB-2.5")
        bus_pos, bus_neg = bus.run("DC+", 1)[1], bus.run("DC-", 1)[1]
    with u.group("S1", "Board") as group:
        pcb = u.add(_unit("board", _board), "B1")
        p1 = u.device(None, "DEMO-HSG-4F", name="p1")
        fr.mate(p1, pcb.j1)
        load = u.device("A1", "DEMO-CTRL-SUPPLY-2DO-1AI")
        p2 = u.device(None, "DEMO-HSG-4F", name="p2")
        fr.mate(p2, pcb.j2)
        _feed(plus, minus, p1.x1[1], p1.x1[2])
        for i, target in enumerate((load["OUT1-"], load["SGND"], load["S24V"]), 1):
            fr.series(p2.x1[i], target, wire=(WH, 0.25))
    fr.layout.break_before(group)
    u.dc_supply("Bus", plus=bus_pos, minus=bus_neg, voltage=900, names=("DC+", "DC-"))
    with u.group("OUT", "Contacts"):
        first, second = (u.device(tag, "DEMO-RLY-2CO-24") for tag in ("Q1", "K2"))
        fr.series(bus_pos.inner, first.co_1[11], wire=fr.BUSBAR)
        fr.series(plus, second.co_1[11], wire=(RD, 0.5))
    return _Box()


@pytest.mark.rule("G06-WIRES")
def test_a_tag_lead_at_a_mated_pin_clears_the_next_pins_supply_symbol(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    package = tmp_path / "fieldcase_lead_parts"
    (package / "parts").mkdir(parents=True)
    (package / "__init__.py").write_text("", encoding="utf-8")
    (package / "library.toml").write_text('schema = 2\nname = "fieldcase_lead_parts"\nversion = "0.1.0"\ndescription = "Planted"\n', encoding="utf-8")
    (package / "parts" / "cpu.toml").write_text(_PART, encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path))
    design = fr.design("fieldcase_lead_parts", "demo_parts")
    design.layout.profile(hide_unused_pins=True)
    result = fr.build(design, unit_document(design.add(_unit("box", _box), "U1")))
    assert [f"{f.code} {f.message}" for f in result.findings if f.severity is fr.Severity.ERROR] == []
    expect_codes(result, "TEXT_HIDES_TEXT")  # a supply symbol's text hides a reference beside it: not this case's defect
