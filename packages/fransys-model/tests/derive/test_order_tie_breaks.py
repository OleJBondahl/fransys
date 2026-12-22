"""Tie-breaks that pick a printed or drawn result have their home in `derive.order` (R6256, R6262)."""

from types import SimpleNamespace
from typing import Any

from fransys_model.derive import order


def test_each_tie_break_is_decided_by_its_order_home_whatever_the_input_order() -> None:
    assert order.deepest_node({1: 2, 2: 2, 3: 1}, [3, 1, 2]) == 2
    assert order.first_seen([2, 1, 2, 3, 1]) == (2, 1, 3)
    assert order.terminal_first(["a", "T1", "b", "T2"], ["T1", "T2"]) == ["T1", "a", "b", "T2"]
    group: list[Any] = [SimpleNamespace(key=k) for k in ("k2", "k1", "k3")]
    assert order.box_lead(group).key == "k1"
