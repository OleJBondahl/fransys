"""Field case (KI-1491, closed): the widen loop's re-cut of a 17+17 switch-pole fan puts all 34 terminals on one page; 32 connections are not drawn.
Pin capacity (R4279): the 34 connections run through 17 two-pole switches, a pole pin carrying one conductor each side, not 17 on one pin.
Field case (KI-412, KI-537, closed): a supply cabled to a cabinet whose three phases fan from one breaker to five starters."""
# The repro is valid (X1 marks the supply only, the pumps' PE points sit on X5): no 3-piece net at six salts.

from collections import Counter
from typing import Any, NamedTuple

import fransys as fr
import pytest
from _factory import folded
from _model_build_cover import cabinet_document, unit_document
from fransys.colours import BK, BN, GNYE, GY, RD
from fransys_el.drawing_invariants import page_overlaps

from fransys_layout.core import widen


class _Io(NamedTuple):
    X1: fr.TerminalStrip


@fr.unit("fan", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _fan(u: fr.Design) -> _Io:
    x1 = u.terminal_strip("X1", "DEMO-TB-2.5", 34)
    x2 = u.terminal_strip("X2", "DEMO-TB-2.5", 34)
    for k in range(1, 18):
        s = u.device(f"S{k}", "DEMO-SWITCH-DC-2P")
        for pole in (1, 2):
            n = k + 17 * (pole - 1)
            fr.series(x1[n], s.main.pole(pole), x2[n], wire=(RD, 100))
    return _Io(x1)


def test_a_forced_recut_of_a_switch_fan_draws_every_connection(monkeypatch: pytest.MonkeyPatch) -> None:
    true, calls = widen.overflows, []

    def once(*args):
        calls.append(1)
        return (object(),) if len(calls) == 1 else true(*args)

    monkeypatch.setattr(widen, "overflows", once)
    d = fr.design("demo_parts")
    d.add(_fan, "U1", location=None)
    found = Counter(f.code for f in fr.build(d, unit_document("fan")).findings)
    assert found["CONNECTION_NOT_DRAWN"] == 0


_PH = (BN, BK, GY)
_PUMPS = 5


class _FanIo(NamedTuple):
    L1: fr.Run
    L2: fr.Run
    L3: fr.Run
    PE: fr.Run
    U: fr.Run
    V: fr.Run
    W: fr.Run
    PE_LOAD: fr.Run


def _supply_fan(u: Any, *, motors_inside: bool, flagged: bool = False) -> _FanIo:
    with u.group("SUP", "Supply"):
        x1 = u.terminal_strip("X1", "DEMO-TB-2.5", pe="DEMO-TB-PE-2.5", interface=True)
        l1, l2, l3 = (x1.run(k, 1) for k in ("L1", "L2", "L3"))
        pe_in = x1.run("PE", 1)
        pe = u.terminal_strip("X5", "DEMO-TB-2.5", pe="DEMO-TB-PE-2.5").run(
            "PE", _PUMPS, bridged=True, rail=fr.PE if flagged else None
        )  # one point a pump (R1266)
        u.ac_supply("mains", 230, l1[1], l2[1], l3[1])
        q1 = u.device("Q1", "DEMO-MCB-3P")
        for run, pin, colour in ((l1, "1", BN), (l2, "3", BK), (l3, "5", GY)):
            fr.series(run[1].inner, getattr(q1.element, pin), wire=(colour, 2.5))
        x4 = u.terminal_strip("X4", "DEMO-TB-2.5-TWIN")
        rails = [x4.run(k, _PUMPS, bridged=True) for k in ("L1", "L2", "L3")]
        for rail, pin, colour in zip(rails, ("2", "4", "6"), _PH, strict=True):
            fr.series(getattr(q1.element, pin), rail[1].inner, wire=(colour, 2.5))
    x3 = u.terminal_strip("X3", "DEMO-TB-2.5", pe="DEMO-TB-PE-2.5", interface=not motors_inside)
    mu, mv, mw, mpe = (x3.run(k, _PUMPS) for k in ("U", "V", "W", "PE"))
    for n in range(1, _PUMPS + 1):
        with u.group(f"P{n}", f"Pump {n}"):
            ct, ov = u.device(f"Q{n}1", "DEMO-CTR-3P-24"), u.device(f"B{n}2", "DEMO-OVERLOAD-3P")
            for i in range(3):
                fr.series(rails[i][n].inner, ct.main[2 * i + 1], wire=(_PH[i], 1.5))
                fr.series(ct.main[2 * i + 2], ov.main[2 * i + 1], wire=(_PH[i], 1.5))
                fr.series(ov.main[2 * i + 2], (mu, mv, mw)[i][n].inner, wire=(_PH[i], 1.5))
            fr.series(pe[n].inner, mpe[n].inner, wire=(GNYE, 1.5))
    fr.earth(pe_in[1], pe[1], *(mpe[n] for n in range(1, _PUMPS + 1)))
    if motors_inside:
        _motors(u, (mu, mv, mw, mpe))
    return _FanIo(l1, l2, l3, pe_in, mu, mv, mw, mpe)


def _motors(u: Any, runs: tuple[fr.Run, ...]) -> None:
    """The five motors and their cables, authored inside the unit."""
    for n in range(1, _PUMPS + 1):
        with u.group(f"P{n}", f"Pump {n}"):
            m, cable = u.device(f"M{n}", "DEMO-MOTOR-4KW"), u.cable(f"W{n}1", "DEMO-CBL-4G1.5", length_m=15)
            for core, (run, pin) in enumerate(zip(runs, ("U", "V", "W", "PE"), strict=True), start=1):
                cable.core(core, run[n], getattr(m.motor, pin))


@fr.unit("demo-cab", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB", title="Cabinet")
def _cabinet(u: Any) -> _FanIo:
    return _supply_fan(u, motors_inside=False)


@fr.unit("demo-cab", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB", title="Cabinet")
def _cabinet_in(u: Any) -> _FanIo:
    return _supply_fan(u, motors_inside=True)


@fr.unit("demo-cab", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB", title="Cabinet")
def _cabinet_flagged(u: Any) -> _FanIo:
    return _supply_fan(u, motors_inside=True, flagged=True)


@folded
def _built(*, motors_inside: bool = False, flagged: bool = False) -> Any:
    d = fr.design("demo_parts", location="EXT")
    d.location("EXT", "External")
    cab = d.add(_cabinet_flagged if flagged else _cabinet_in if motors_inside else _cabinet, "U1", location=None)
    with d.group("SUP", "Supply"):
        x0 = d.terminal_strip("X2", "DEMO-TB-2.5", pe="DEMO-TB-PE-2.5")
        w1 = d.cable("W1", "DEMO-CBL-4G1.5", length_m=10)
        for core, (outside, inside) in enumerate(zip((x0.run(k, 1) for k in ("L1", "L2", "L3", "PE")), cab[:4], strict=True), start=1):
            w1.core(core, outside[1], inside[1])
    if not motors_inside:
        _motors(d, cab[4:])
    return fr.build(d, cabinet_document(cab))


def test_no_net_of_a_cut_fan_draws_as_three_pieces() -> None:
    """KI-412: the fan's phases each stay one net on the drawing, whatever page the cut falls on."""
    findings = _built().findings
    assert not [f.message for f in findings if f.severity.name == "ERROR"], "the drawing must be made for the check to mean anything"
    assert not [f.message for f in findings if f.code in ("CONNECTION_NOT_DRAWN", "DANGLING_WIRE_END")]


def test_motors_inside_the_unit_draw_without_an_error() -> None:
    """KI-918, KI-919: the same fan with the motors authored inside the unit draws with no SHORT, no wire-meets-net, no JUNCTION ERROR.

    R4237: no marker stands on a pin string here (main drew 2 SLOT-against-marker members); one build, so the sweep sees no new instance.
    """
    built = _built(motors_inside=True)
    assert not [f"{f.code}: {f.message}" for f in built.findings if f.severity.name == "ERROR"]
    assert not [m for drawing in built.drawings.values() for m in page_overlaps(drawing)[1] if "(SLOT" in m and "marker" in m]


def test_the_route_and_reference_loop_settles_on_a_cut_fan(monkeypatch: Any) -> None:
    """R3829: each loop is bounded and its last round stands its labels where the round before did (no oscillation)."""
    from fransys_layout.core import route_loop

    loops: list[list[Any]] = []
    stand = route_loop._stand

    def spy(plan: Any, *args: Any) -> Any:
        rnd = stand(plan, *args)
        if not plan.lost:
            loops.append([])
        loops[-1].append((rnd.asks, rnd.markers, rnd.routes.labels))
        return rnd

    monkeypatch.setattr(route_loop, "_stand", spy)
    vars(_built)["__wrapped__"](motors_inside=True)  # run unmemoised under the spy
    assert any(len(rounds) > 2 for rounds in loops), "a loop whose second round stands labels for a third is the one that can oscillate"
    for rounds in loops:
        assert len(rounds) <= 11
        assert len(rounds) < 3 or rounds[-1][2] == rounds[-2][2], "the last round stands every label where the round before did"


# TEXT_HIDES_TEXT: a falling stock of this file's builds, KI-1133 (R2647, TEXT-WIRE P0).


def test_a_flagged_pe_run_wired_to_the_supply_pe_draws_without_no_cell() -> None:
    """KI-1614, closed: X5 flagged as a rail plus the X1-X5 PE:1 wire (the shape that raised NO_CELL) draws with no NO_CELL and no error."""
    findings = _built(motors_inside=True, flagged=True).findings
    assert not [f"{f.code}: {f.message}" for f in findings if f.severity.name == "ERROR" or f.code in ("NO_CELL", "CONNECTION_NOT_DRAWN")]


def test_a_cut_fans_width_is_its_current_columns_row_width(monkeypatch: pytest.MonkeyPatch) -> None:
    """R5490: the wrap test reads the width of the block's columns as the cut left them (a 6-column piece was priced as 464, its row is 648)."""
    from fransys_layout.core import cut
    from fransys_layout.core.arrow_reserve import legs_x
    from fransys_layout.core.pack_row import row_width
    from fransys_layout.core.rowspec import one_row

    read: list[tuple[int, int]] = []
    plan_unit = cut.plan_unit

    def spy(unit: Any, env: Any, *args: Any) -> Any:
        result = plan_unit(unit, env, *args)
        flow, problem, options = env
        read.extend(
            (w, row_width(one_row(b.columns, (b,), flow, problem, options)) + legs_x(result[0].arrows, b.anchor or b.id, b.columns))
            for b in unit.blocks
            if (w := result[0].widths.get(b.id))
        )
        return result

    monkeypatch.setattr(cut, "plan_unit", spy)
    vars(_built)["__wrapped__"](motors_inside=True)  # run unmemoised under the spy
    assert read
    assert all(width == row for width, row in read)


@pytest.mark.rule("ROW-ON-GRID")
def test_every_wire_point_of_the_recut_fan_stands_on_the_wiring_grid() -> None:
    """R5646: a footprint is whole cells, so no wire point of the recut fan with its motors inside lies between two grid lines."""
    drawings = _built(motors_inside=True).drawings.values()
    assert [pt for d in drawings for w in d.wires for pt in w.points if pt[0] % 8 or pt[1] % 8] == []
