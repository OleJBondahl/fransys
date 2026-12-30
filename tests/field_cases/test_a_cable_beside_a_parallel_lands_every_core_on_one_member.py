"""Field case: a cable beside a parallel group lands all its cores, PE too, on one member.
The bug: the live cores moved to the first member in wiring order and PE stayed on the first
listed one; a core wired by hand to that member moved as well (PARALLEL-ORDER-RECORD review)."""

import fransys as fr
import pytest
from _field_shared import core_ends
from fransys.colours import BK

from fransys_model.derive import core_list_rows, port_designation
from fransys_model.vocab import NetClass
from fransys_model.vocab.tables import nodes


def _motors(order: tuple[str, str], pe: str | None) -> tuple[list[tuple[str, str]], list[str]]:
    """The core ends and the PE net pins of two motors listed in `order`, fed from `X1`."""
    d = fr.design("demo_parts")
    x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 4, pe=pe)
    motors = [d.device(t, "DEMO-MOTOR-4KW") for t in order]
    q1 = d.device("Q1", "DEMO-MCB-3P")
    fr.series(q1.element, x1, d.cable("W1", "DEMO-CBL-4G1.5"), fr.parallel(*motors), wire=(BK, 1.5))
    model = fr.build(d).model
    cores = sorted(core_ends(row) for row in core_list_rows(model))
    earthed = sorted(port_designation(model, p) for n in nodes(model).values() if n.net_class is NetClass.PE for p in n.ports)
    return cores, earthed


@pytest.mark.parametrize("pe", [None, "DEMO-TB-2.5PE"])
def test_pe_lands_with_the_live_cores_in_either_call_order(pe: str | None) -> None:
    cores, earthed = _motors(("M2", "M1"), pe)
    ends = [end for pair in cores for end in pair if end and end.startswith("-M")]
    assert (cores, earthed) == _motors(("M1", "M2"), pe)
    assert sorted(end.split(":")[0] for end in ends) == ["-M1"] * 4
    assert "-M1:PE" in ends
    assert earthed == ([] if pe else ["-M1:PE"])


@pytest.mark.rule("PARALLEL-LOOP-ORDER")
@pytest.mark.parametrize("tags", [("A1", "A2"), ("A2", "A1")])
def test_the_earth_core_lands_on_the_first_member_with_a_pe_port(tags: tuple[str, str]) -> None:
    def build(order: tuple[int, int]) -> list[tuple[str, str]]:
        d = fr.design("demo_parts")
        motor, breaker = d.device(tags[0], "DEMO-MOTOR-4KW"), d.device(tags[1], "DEMO-MCB-3P")
        members = (motor, breaker.element)
        q1 = d.device("Q1", "DEMO-MCB-3P")
        fr.series(q1.element, d.cable("W1", "DEMO-CBL-4G1.5"), fr.parallel(*(members[i] for i in order)), wire=(BK, 1.5))
        return sorted(core_ends(row) for row in core_list_rows(fr.build(d).model))

    cores = build((0, 1))
    assert cores == build((1, 0))
    ends = [end for pair in cores for end in pair]
    assert f"-{tags[0]}:PE" in ends  # the motor's PE port, though the breaker may be first in order
    assert sum(end.startswith("-A1:") for end in ends) >= 3  # the live cores follow the first in order


def test_a_core_wired_by_hand_to_a_member_stays_on_it() -> None:
    d = fr.design("demo_parts")
    x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 4)
    f2, f1 = (d.device(t, "DEMO-MCB-C6").element for t in ("F2", "F1"))
    lamp = d.device("H1", "DEMO-LAMP-24").lamp
    d.cable("W2", "DEMO-CBL-3X0.34").core(1, f2.terminals[1], x1[3])
    fr.series(x1[1], fr.parallel(f2, f1), d.cable("W1", "DEMO-CBL-3X0.34"), lamp, x1[2], wire=(BK, 0.5))
    ends = {row.cable: core_ends(row) for row in core_list_rows(fr.build(d).model) if row.end_a}
    assert "-F2:2" in ends["-W2"]
    assert "-F1:2" in ends["-W1"]


@pytest.mark.parametrize("order", [(0, 1), (1, 0)])
def test_a_cable_with_no_earth_core_is_refused_when_any_member_has_a_pe_port(order: tuple[int, int]) -> None:
    d = fr.design("demo_parts")
    members = (d.device("A1", "DEMO-MCB-3P").element, d.device("M1", "DEMO-MOTOR-4KW"))
    q1 = d.device("Q1", "DEMO-MCB-3P")
    group = fr.parallel(*(members[i] for i in order))
    with pytest.raises(fr.AuthorError, match=r"W1 has no GNYE core for the PE end of the last element"):
        fr.series(q1.element, d.cable("W1", "DEMO-CBL-3X0.34"), group, wire=(BK, 0.5))
