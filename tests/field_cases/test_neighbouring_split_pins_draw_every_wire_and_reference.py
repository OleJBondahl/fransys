"""Neighbouring pins each feed a local load and loads another drawing shows, so each splits its reference off.
Every leg went right, over the next pin's dot (R7492); on a box the pitch did not hold the leg's box (R7506)."""

from typing import Any

import fransys as fr
import pytest


def _supply(d: Any, far: Any, lamps: int) -> None:
    g1 = d.device("G1", "DEMO-PSU-24")
    plus, minus = getattr(g1.output, "+"), getattr(g1.output, "-")
    fr.series(plus, d.device("H9", "DEMO-LAMP-24").lamp, minus)
    for n in range(1, lamps + 1):
        fr.series(plus, d.device(f"H{n}", "DEMO-LAMP-24", location=far).lamp, minus)


def _short_named_supply(d: Any, _far: Any, lamps: int) -> None:
    _supply(d, d.location("L2", "Cabinet door"), lamps)  # R7492's short place name: the pitch alone holds no leg's box


def _motors(d: Any, far: Any, pins: tuple[Any, Any, Any], motors: int) -> None:
    local = d.device("M9", "DEMO-MOTOR-4KW")
    for m in [local, *(d.device(f"M{n}", "DEMO-MOTOR-4KW", location=far) for n in range(1, motors + 1))]:
        for pin, end in zip(pins, ("U", "V", "W"), strict=True):
            fr.series(pin, getattr(m.motor, end))


def _three_phases(d: Any, far: Any, motors: int) -> Any:
    x0 = d.terminal_strip("X0", "DEMO-TB-2.5", 4)
    ac = d.ac_supply("400V", 230, x0[1], x0[2], x0[3], n=x0[4])
    q1 = d.device("Q1", "DEMO-MCB-3P")
    for phase, pole in zip((ac.L1, ac.L2, ac.L3), (1, 3, 5), strict=True):
        fr.series(phase, q1.element[pole])
    _motors(d, far, (q1.element[2], q1.element[4], q1.element[6]), motors)
    return q1, x0


def _unequal_poles(d: Any, far: Any, motors: int) -> None:
    q1, x0 = _three_phases(d, far, motors)
    for pole, lamps in ((2, 3), (4, 1)):
        for n in range(lamps):
            fr.series(q1.element[pole], d.device(f"H{pole}{n}", "DEMO-LAMP-24", location=far).lamp, x0[4])


def _drive(d: Any, far: Any, motors: int) -> None:
    """A box whose three output pins stand on one column: the symbol's own spacing, no solved pitch."""
    x0 = d.terminal_strip("X0", "DEMO-TB-2.5", 4)
    ac = d.ac_supply("400V", 230, x0[1], x0[2], x0[3], n=x0[4])
    t1 = d.device("T1", "DEMO-VFD-4KW")
    for phase, end in zip((ac.L1, ac.L2, ac.L3), ("L1", "L2", "L3"), strict=True):
        fr.series(phase, getattr(t1.input, end))
    _motors(d, far, (t1.output.U, t1.output.V, t1.output.W), motors)


def _card(d: Any, far: Any, lamps: tuple[int, ...]) -> None:
    """A box whose pitch is solved: each output drives a local lamp and `lamps` of them at the far place."""
    minus = getattr(d.device("G1", "DEMO-PSU-24").output, "-")
    k1 = d.device("K1", "DEMO-PLC-DO-16P")
    n = 0
    for output, count in enumerate(lamps, 1):
        for i in range(count + 1):
            n += 1
            at = {"location": far} if i else {}
            fr.series(getattr(k1, f"do_{output}"), d.device(f"H{n}", "DEMO-LAMP-24", **at).lamp, minus)


def _one_loaded(output: int, lamps: int) -> tuple[int, ...]:
    return tuple(lamps if o == output else 1 for o in range(1, 7))


@pytest.mark.parametrize(
    ("circuit", "loads"),
    [
        *((_supply, n) for n in (3, 4, 8)),
        (_short_named_supply, 3),
        *((_three_phases, n) for n in (4, 6)),
        *((_unequal_poles, n) for n in (4, 6)),
        *((_drive, n) for n in (3, 4, 6)),
        *((_card, _one_loaded((n - 1) % 6 + 1, n)) for n in range(1, 11)),  # 1 to 10 far lamps, every output loaded once
        (_card, _one_loaded(4, 9)),  # 9 far lamps on output 4, beside the next output's wire
        (_card, (1,) * 8),  # a full row of split outputs, for its width
    ],
)
def test_every_split_pin_draws_its_wire_and_its_reference(circuit: Any, loads: Any) -> None:
    d = fr.design("demo_parts", location="CAB")
    d.project(title="T", number="P-1", customer="C", revision=1, author="XX")
    d.revision(1, date="2026-12-29", text="First issue", created="XX")
    circuit(d, d.location("L1234567890ABC", "Field box"), loads)  # a long place name widens each box
    built = fr.build(d, fr.document("sys", None, pages=(fr.PageKind.SCHEMATIC,)))
    assert [f.code for f in fr.check(built) if f.severity is not fr.Severity.INFO] == []
