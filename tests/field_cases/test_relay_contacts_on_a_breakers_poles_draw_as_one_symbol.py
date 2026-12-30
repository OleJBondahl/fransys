"""Field case: three contacts of one relay each switch one pole of a breaker's line to a motor.
The bug: the contacts of one coil drew as three symbols unless the author grouped them with `fr.poles` (author-0046, layout-0227).
Fixed by MULTIPOLE-P2 (R4745, R4868): contacts of one coil that join the poles of one multi-pole function, one each, draw as one symbol."""

from typing import Any

import fransys as fr
import pytest
from _drawn_pages import drawn_pages
from _factory import folded
from _model_build_cover import unit_document

from fransys_model import derive
from fransys_model.derive import pole_gangs, schematic_functions

_TOP = 4  # the three poles, as (pole, QA load pin, motor pin)
_POLES = tuple(zip(range(1, _TOP), ("2", "4", "6"), ("U", "V", "W"), strict=True))


def gang_design(*, apart: bool = False):
    """K1.co_1..3 each between a QA pole and a motor pole (`apart`: in two lamp circuits instead), and the cabinet."""
    d = fr.design("demo_parts", location="CAB")
    cabinet = d.location("CAB", "Cabinet")  # the document subject
    xa = d.terminal_strip("XA", "DEMO-TB-2.5", pe="DEMO-TB-PE-2.5")
    a = d.ac_supply("A", "230", xa[1], xa[2], xa[3], names=("A_L1", "A_L2", "A_L3"))
    dc = d.dc_supply("24VDC", d.device("G1", "DEMO-PSU-24"))
    k1 = d.device("K1", "DEMO-RLY-4CO-24")
    fr.series(dc.plus, k1.coil, dc.minus, wire=0.75)
    if apart:
        xb = d.terminal_strip("XB", "DEMO-TB-2.5")
        for i, (lamp, co) in enumerate(zip(("H1", "H2"), (k1.co_1, k1.co_2), strict=True)):
            fr.series(xb[1 + i], co.make, d.device(lamp, "DEMO-LAMP-24"), xb[3 + i], wire=0.75)
        return d, cabinet
    qa, m1 = d.device("QA", "DEMO-MCB-3P"), d.device("M1", "DEMO-MOTOR-4KW")
    fr.series(a, qa.element, wire=2.5)
    for k, co in enumerate((k1.co_1, k1.co_2, k1.co_3), 1):
        fr.series(qa.element.pole(k), co.make, m1.motor.pole(k), wire=2.5)
    fr.earth(m1.motor.PE, xa.run("PE", 1)[1])
    xb = d.terminal_strip("XB", "DEMO-TB-2.5")
    fr.series(xb[1], k1.co_4.make, d.device("H1", "DEMO-LAMP-24"), xb[2], wire=0.75)
    return d, cabinet


@folded
def _built(*, apart: bool = False) -> fr.BuildResult:
    d, cabinet = gang_design(apart=apart)
    return fr.build(d, unit_document(cabinet))


def _gangs(model):
    return pole_gangs(model, frozenset(schematic_functions(model)))


def _symbols(model) -> list[Any]:
    return [s for drawing in drawn_pages(model).values() for s in drawing.symbols]


def _marked(model) -> list[set[str]]:
    return [{t for slot, t in s.slots if slot.startswith("marking.")} for s in _symbols(model)]


def test_each_contact_joins_its_breaker_pole_and_its_motor_pole() -> None:
    rows = derive.wire_rows(_built().model)
    ends = {frozenset((r.from_, r.to)) for r in rows}
    for pole, line, motor in _POLES:
        assert frozenset((f"+CAB-QA:{line}", f"+CAB-K1:{pole}1")) in ends
        assert frozenset((f"+CAB-K1:{pole}4", f"+CAB-M1:{motor}")) in ends
    assert sum(f"-K1:{_TOP}" in r.from_ + r.to for r in rows) == 2, "co_4 is wired to its lamp only"


def test_the_three_contacts_are_one_three_pole_gang() -> None:
    (gang,) = _gangs(_built().model)
    assert gang.poles == _TOP - 1
    assert len(gang.members) == _TOP - 1


def test_the_gang_draws_as_one_symbol_with_every_pole_marked() -> None:
    wanted = {f"{pole}{end}" for pole in range(1, _TOP) for end in "14"}
    assert sum(wanted <= marks for marks in _marked(_built().model)) == 1


def test_the_fourth_contact_draws_as_its_own_symbol_apart_from_the_gang() -> None:
    marks = _marked(_built().model)
    assert sum({"41", "44"} <= m for m in marks) == 1
    assert not any({"41", "11"} <= m for m in marks)


def test_the_three_pole_build_shows_no_wire_meets_net() -> None:
    assert "WIRE_MEETS_NODE" not in {f.code for f in _built().findings}


def test_contacts_in_two_circuits_stay_two_symbols() -> None:
    """R2447 A1: no neighbour's poles join them, so they draw apart with references."""
    built = _built(apart=True)
    assert _gangs(built.model) == ()
    marks = _marked(built.model)
    assert sum({"14", "24"} & m != set() for m in marks) == 2
    assert not any({"14", "24"} <= m for m in marks)


def _gang_beside_circuit_and_apart() -> None:
    test_the_gang_draws_as_one_symbol_with_every_pole_marked()
    test_contacts_in_two_circuits_stay_two_symbols()


@pytest.mark.rule("LOOK")
@pytest.mark.parametrize("case", [pytest.param(_gang_beside_circuit_and_apart, id="M1/actuator-placement")])
def test_symbol_law(case) -> None:
    """Class test of M1: contacts moved together draw as one symbol in one block, and apart as their own."""
    case()
