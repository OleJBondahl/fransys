"""The parallel-loop pass chains a group in designation order, however the call listed it (R4297)."""

from collections import Counter

import fransys as fr
import pytest
from _expected_codes import expect_codes
from fransys.colours import BK, BU
lazy from fransys_author.surface._wire import WireArg

from fransys_model import derive
from fransys_model.vocab.tables import conductors

_F = "DEMO-MCB-C6"


def _wired(tags: tuple[str, ...], wire: WireArg = (BK, 0.5)) -> fr.BuildResult:
    """`X1:1`, the breakers `tags` in parallel, `X1:2`; a tag of `""` leaves the breaker untagged."""
    d = fr.design("demo_parts")
    x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 2)
    breakers = [d.device(t, _F).element if t else d.device(None, _F, name="extra").element for t in tags]
    fr.series(x1[1], fr.parallel(*breakers), x1[2], wire=wire)
    return fr.build(d)


def _pairs(result: fr.BuildResult) -> list[tuple[str, str]]:
    return sorted((row.from_, row.to) for row in derive.wire_rows(result.model))


def test_a_designation_is_compared_by_its_number() -> None:
    assert ("-F2:1", "-F10:1") in _pairs(_wired(("F10", "F2")))


def test_an_untagged_member_is_ordered_by_its_assigned_number() -> None:
    assert ("-F1:1", "-F2:1") in _pairs(_wired(("F2", "")))


def test_both_call_orders_give_the_same_wires_and_a_member_takes_two_at_most() -> None:
    tags = ("F4", "F1", "F6", "F2", "F5", "F3")
    pairs = _pairs(_wired(tags))
    assert pairs == _pairs(_wired(tuple(reversed(tags))))
    assert max(Counter(end for pair in pairs for end in pair).values()) <= 2


def test_a_busbar_links_the_group_and_draws_no_wire() -> None:
    result = _wired(("F2", "F1"), wire=fr.BUSBAR)
    kinds = [c.kind.value for c in conductors(result.model).values()]
    assert (kinds.count("busbar"), _pairs(result)) == (len(kinds), [])


def _twice(first: tuple[str, float], second: tuple[str, float]) -> fr.BuildResult:
    d = fr.design("demo_parts")
    x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 3)
    group = [d.device(t, _F).element for t in ("F2", "F1")]
    fr.series(x1[1], fr.parallel(*group), x1[3], wire=first)
    fr.series(x1[2], fr.parallel(*reversed(group)), x1[3], wire=second)
    return fr.build(d)


@pytest.mark.parametrize(("second", "clashes"), [((BK, 0.5), False), ((BU, 0.5), True)])
def test_two_series_that_share_a_group_agree_on_its_wire(second: tuple[str, float], *, clashes: bool) -> None:
    result = _twice((BK, 0.5), second)
    found = [f for f in result.findings if f.code == "WIRE_ROW_UNRESOLVED"]
    if clashes:
        expect_codes(result, "WIRE_ROW_UNRESOLVED")
    assert bool(found) is clashes
    assert all("give both series one wire=" in f.message for f in found)


def test_a_member_listed_twice_is_chained_once() -> None:
    d = fr.design("demo_parts")
    x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 2)
    f1, f2 = (d.device(t, _F).element for t in ("F1", "F2"))
    fr.series(x1[1], fr.parallel(f2, f1, f2), x1[2], wire=(BK, 0.5))
    assert _pairs(fr.build(d)) == _pairs(_wired(("F1", "F2")))
