"""Field case: part-less external boxes with named pins, cabled to a unit that exposes a strip, a PE terminal and three detectors, with earth bonds.
The build places every anchored earth symbol (consumer 0.22.3 item 3b, KI-694)."""

from contextlib import nullcontext
from typing import Any, NamedTuple

import fransys as fr
from _expected_codes import expect_codes
from _factory import folded
from _model_build_cover import _COVER
from fransys.colours import GNYE
from fransys_el import symbol_kit
from fransys_el.drawn_netlist import drawn_netlist

from electrical_symbols import LIBRARY
from fransys_model.derive import port_designation
from fransys_model.kernel import id_namespace

_CABLE, _SIG, _TB, _PE, _N = "DEMO-CBL-4G1.5", "DEMO-CBL-8G0.75", "DEMO-TB-2.5", "DEMO-TB-PE-2.5", 15


class _Io(NamedTuple):
    x7: Any
    pe: Any
    dets: tuple[Any, ...]


@fr.unit("demo-box", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _box(d: Any) -> _Io:
    dets = tuple(d.device(f"B{n}", "REPRO-DETECTOR", interface=True) for n in (1, 2, 3))
    return _Io(d.terminal_strip("X7", _TB, _N, interface=True), d.terminal_strip("PE", _PE, 1, interface=True), dets)


def _design() -> tuple[Any, Any]:
    d = fr.design("demo_parts", "intake_parts")
    d.project(title="Demo plant", number="P-1", customer="Demo Co", revision=1, author="d")
    d.revision(1, date="2026-01-01", text="first", created="AB")
    room = d.location("ROOM", "Equipment room")
    ctrl = d.location("CTRL", "Control room")
    u = d.add(_box, "U1", location=room)
    with d.group("GAS", "Detection"):
        pins = (*(f"T-1:{n}" for n in "123"), *(f"T-3:{n}" for n in range(1, _N + 1)), *(f"T-5 {g}:{p}" for g in "ABC" for p in ("0", "+", "1")))
        a2 = d.device("A2", None, external=True, location=room, pins=pins)
        sup = ("Supply L", "Supply N", "Supply PE", "Loop Out+", "Loop Out-", "Loop In+", "Loop In-", "R1 C", "R1 NO", "R2 C", "R2 NO")
        a3 = d.device("A3", None, external=True, location=room, pins=sup)
        a6 = d.device("A6", None, external=True, location=room, pins=("Q1:2", "Q1:4", "L", "N", "Q2:2", "Q2:4", "PE", "PE2"))
        a1 = d.device("A1", None, external=True, location=ctrl, pins=("Ch6 +", "Ch6 -", "Ch7 +", "Ch7 -"))
        w1 = d.cable("W1", _CABLE, external=True)
        w1.core(GNYE, a2["T-1:3"], a6["PE"])
        fr.series((a2["T-1:1"], a2["T-1:2"]), w1, (a6["L"], a6["N"]))
        fr.earth(a2["T-1:3"], a6["PE"])
        w2 = d.cable("W2", _SIG, external=True)
        fr.series((a3["Supply L"], a3["Supply N"], a3["Supply PE"]), w2, (a6["Q2:2"], a6["Q2:4"], a6["PE2"]))
        w5 = d.cable("W5", _CABLE, external=True)
        w5.core(GNYE, u.pe[1].outer, a6["PE"])
        w5.spare()
        fr.earth(u.pe[1], a6["PE"])
        w27 = d.cable("W27", _SIG, external=True)
        fr.series((a3["R1 C"], a3["R1 NO"], a3["R2 C"]), w27, (a1["Ch6 +"], a1["Ch6 -"], a1["Ch7 +"]))
        w27.spare()
        w25 = d.cable("W25", _SIG, external=True)
        fr.series((u.dets[0].signal[3], u.dets[0].signal[4], u.dets[1].signal[3]), w25, (a3["Loop Out+"], a3["Loop Out-"], a3["Loop In+"]))
        for n, (s, g) in enumerate(zip(u.dets, "ABC", strict=True)):
            w = d.cable(f"W1{n}", _SIG, external=True)
            fr.series((s.supply[1], s.supply[2], s.signal[7]), w, (a2[f"T-5 {g}:0"], a2[f"T-5 {g}:+"], a2[f"T-5 {g}:1"]))
            w.spare()
        for k in range(0, _N, 3):
            w = d.cable(f"W2{k}", _SIG, external=True)
            fr.series(u.x7[k + 1 : k + 4], w, tuple(a2[f"T-3:{n}"] for n in range(k + 1, k + 4)))
    return d, room


@folded
def _salt_build(salt: str) -> Any:
    d, room = _design()
    docs = (
        fr.document(fr.DocumentPreset.SYSTEM, None, cover=_COVER),
        fr.document(fr.DocumentPreset.CABINET_SCHEMATIC, room, cover=_COVER),
        fr.document(fr.DocumentPreset.CABINET_SCHEMATIC, "demo-box", cover=_COVER),
    )
    with id_namespace(salt) if salt != "-" else nullcontext():
        result = fr.build(d, *docs)
    expect_codes(result, "CONNECTION_NOT_DRAWN")  # 2 conductors of the box drawn nowhere, KI-1648 (R4904, R4926)
    return result


_SALTS = ("-", "a", "b", "c", "d", "e")


def test_a_partless_external_box_with_named_pins_cabled_to_a_unit_finds_a_pose() -> None:
    for salt in _SALTS:
        result = _salt_build(salt)
        expect_codes(result, "CONNECTION_NOT_DRAWN")  # the earth conductor of A6.PE: drawn nowhere, KI-1619 (R4873)
        assert [f.message for f in result.findings if f.code == "PLACEMENT_PROBLEM"] == [], salt


def test_the_builds_report_no_connection_not_drawn() -> None:
    """KI-1648 (R4904): the partless box draws every conductor; each build, the earth build included, reports 2 CONNECTION_NOT_DRAWN today."""
    builds = {salt: _salt_build(salt) for salt in _SALTS} | {"earth": _earth_build()}
    assert {k: sum(f.code == "CONNECTION_NOT_DRAWN" for f in r.findings) for k, r in builds.items()} == dict.fromkeys(builds, 0)


@folded
def _earth_build() -> Any:
    d, room = _design()
    result = fr.build(
        d,
        fr.document(fr.DocumentPreset.SYSTEM, None, cover=_COVER),
        fr.document(fr.DocumentPreset.CABINET_SCHEMATIC, room, cover=_COVER),
        fr.document(fr.DocumentPreset.CABINET_SCHEMATIC, "demo-box", cover=_COVER),
    )
    expect_codes(result, "CONNECTION_NOT_DRAWN")  # KI-1648 (R4904, R4926)
    return result


def test_the_earth_conductor_of_a_box_pin_is_drawn_to_both_its_ends() -> None:
    """DRAWN-CLAIM-GAP (R4873): T-1:3, A6.PE and U1-PE:1 are one earth net; each port is on a drawn page, ink or a marker reaches it."""
    result = _earth_build()
    net = drawn_netlist(result.model, symbol_kit(result.model, LIBRARY), result.drawings, (), LIBRARY)
    ends = [k for k in net.ids if port_designation(result.model, net.ids[k]).endswith(("-A2:T-1:3", "-A6:PE", "-U1-PE:1"))]
    assert len(ends) >= 3
    assert [p for p in ends if not net.placed.get(p) or not net.reached(p)] == []


def test_the_checker_reports_the_earth_conductor_it_finds_drawn_nowhere() -> None:
    """R4873, R4454: the core's claim no longer stands for ink; both ends of the conductor to U1-PE:1 are reported (drawing fix: MIXED-KIND-NET)."""
    result = _earth_build()
    expect_codes(result, "CONNECTION_NOT_DRAWN")
    named = {port_designation(result.model, f.subjects[0]) for f in result.findings if f.code == "CONNECTION_NOT_DRAWN"}
    assert named == {"-A2:T-1:3", "-U1-PE:1"}
