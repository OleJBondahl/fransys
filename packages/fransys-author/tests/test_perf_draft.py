"""Decision model-0093: `_strip_key` and `s.unit`'s two error-path
scans use `Draft.record_of`, not `Draft.records()` — ordinary authoring never re-sorts the
whole draft to find one record it already knows the id of."""

from typing import Any

import fransys as fr
import pytest
from fransys_author import AuthorError
from fransys_author.design import Design
from fransys_author.surface import design

from fransys_model.kernel import Draft

_STRIP_COUNT = 20


def test_authoring_many_bridges_and_a_repeated_unit_calls_records_zero_times(parts, monkeypatch):
    """At least 20 bridged strips plus a unit built twice (the second call
    hits `s.unit`'s two `record_of` scans) call `Draft.records()` zero times."""
    d = Design(parts)  # build_catalogue's one records() call happens here, outside the span
    calls = 0
    original = Draft.records

    def counting(self: Draft) -> tuple[Any, ...]:
        nonlocal calls
        calls += 1
        return original(self)

    monkeypatch.setattr(Draft, "records", counting)

    s = d.scope("u1")
    s.unit("demo-unit", revision=1, interface="1")
    for i in range(_STRIP_COUNT):
        strip = d.strip(f"X{i}")
        t1, t2 = strip.terminal("TEST-TB"), strip.terminal("TEST-TB")
        d.bridge(t1, t2)
    with pytest.raises(AuthorError, match=r"already has a unit \('demo-unit'\)"):
        s.unit("demo-unit", revision=1, interface="1")

    assert calls == 0


def test_series_between_two_strips_reads_records_in_proportion_to_their_count(parts, monkeypatch):
    """R7490: `series` reads only the records it asks for, so twice the series reads at most twice the records."""
    read: list[object] = []
    records, record_of = Draft.records, Draft.record_of
    monkeypatch.setattr(Draft, "records", lambda self: read.extend(found := records(self)) or found)
    monkeypatch.setattr(Draft, "record_of", lambda self, target: read.append(target) or record_of(self, target))

    def reads(count: int) -> int:
        d = design(parts)
        x1, x2 = d.terminal_strip("X1", "TEST-TB", count), d.terminal_strip("X2", "TEST-TB", count)
        read.clear()
        for number in range(1, count + 1):
            fr.series(x2[number], x1[number])
        return len(read)

    assert reads(16) <= 2 * reads(8)
