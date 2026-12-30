"""Field case: a parallel group's loop runs in designation order, not in the order the call lists it.
The bug: listed F3, F1, F2 wired F3 first and the next group from F2 (owner R4297, R6916)."""

from collections import Counter

import fransys as fr
import pytest
from _field_shared import core_ends
from fransys.colours import BK

from fransys_model import derive
from fransys_model.derive import core_list_rows, port_designation


@pytest.mark.rule("PARALLEL-LOOP-ORDER")
def test_the_loops_and_the_crossing_wire_run_in_designation_order() -> None:
    d = fr.design("demo_parts")
    x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 2)
    f = [d.device(t, "DEMO-MCB-C6").element for t in ("F3", "F1", "F2")]
    h = [d.device(t, "DEMO-LAMP-24").lamp for t in ("H3", "H1", "H2")]
    fr.series(x1[1], fr.parallel(*f), fr.parallel(*h), x1[2], wire=(BK, 0.5))
    pairs = {frozenset((row.from_.rsplit(":", 1)[0], row.to.rsplit(":", 1)[0])) for row in derive.wire_rows(fr.build(d).model)}
    chains = [("-X1", "-F1"), ("-F1", "-F2"), ("-F2", "-F3"), ("-F3", "-H1"), ("-H1", "-H2"), ("-H2", "-H3"), ("-H3", "-X1")]
    assert pairs == {frozenset(pair) for pair in chains}


@pytest.mark.rule("PARALLEL-LOOP-ORDER")
@pytest.mark.parametrize("latch", [("S2", "Q1"), ("Q1", "S2")])
def test_members_at_one_place_stand_together_from_the_place_the_wire_comes_from(latch: tuple[str, str]) -> None:
    d = fr.design("demo_parts")
    door = d.location("DOOR", "Door")
    s1, s2 = (d.device(t, "DEMO-CTR-BLOCK-1NO1NC", location=door) for t in ("S1", "S2"))
    q1 = d.device("Q1", "DEMO-CTR-3P-24")
    make = {"S2": s2.make, "Q1": q1.aux}
    x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 2)
    fr.series(x1[1], s1.brk, fr.parallel(*(make[t] for t in latch)), x1[2], wire=(BK, 0.5))
    rows = derive.wire_rows(fr.build(d).model)
    ends = sorted(sorted(end.rsplit(":", 1)[0].rsplit("-", 1)[1] for end in (row.from_, row.to)) for row in rows)
    assert ends == [["Q1", "S2"], ["Q1", "S2"], ["Q1", "X1"], ["S1", "S2"], ["S1", "X1"]]


@pytest.mark.rule("PARALLEL-LOOP-ORDER")
def test_a_cable_beside_a_group_lands_on_the_first_member_of_the_wiring_order() -> None:
    d = fr.design("demo_parts")
    x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 2)
    f = [d.device(t, "DEMO-MCB-C6").element for t in ("F2", "F1", "F3")]
    h = [d.device(t, "DEMO-LAMP-24").lamp for t in ("H2", "H1", "H3")]
    cable = d.cable("W1", "DEMO-CBL-3X0.34")
    fr.series(x1[1], fr.parallel(*f), cable, fr.parallel(*h), x1[2], wire=(BK, 0.5))
    model = fr.build(d).model
    ends = [port_designation(model, end) for one in derive.conductors(model).values() for end in (one.a, one.b)]
    cores = [end for row in core_list_rows(model) for end in core_ends(row) if end]
    assert sorted(end.rsplit("-", 1)[1] for end in cores) == ["F1:2", "H1:1"]
    assert max(Counter(end for end in ends if end.startswith(("-F", "-H"))).values()) <= 2
