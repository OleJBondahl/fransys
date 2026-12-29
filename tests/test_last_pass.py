"""`last_pass` drops what a superseded pass left in a spied list and keeps the rest."""

from typing import Any

from _last_pass import _drop


def test_a_later_span_of_one_key_replaces_the_earlier_one_and_no_other() -> None:
    solved: list[Any] = ["a1", "b1", "a2"]
    written: list[Any] = ["a1", "b1", "a2"]
    _drop([(solved, "a", 0, 1), (solved, "b", 1, 2), (solved, "a", 2, 3), (written, "a", 0, 1)])
    assert solved == ["b1", "a2"]
    assert written == ["a1", "b1", "a2"], "a span of another list must not replace it"
