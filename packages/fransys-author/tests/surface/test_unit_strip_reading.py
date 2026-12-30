"""R7482: the boundary counts kept per design equal a whole count, and each conductor is read once."""

from typing import Any, NamedTuple

import fransys as fr
import fransys_parts
from fransys_author._draft_view import draft_view
from fransys_author.surface import _unit_strip, design, unit

from fransys_model.derive import wired_inside_outside
from fransys_model.vocab.tables import conductors


class _Io(NamedTuple):
    feed: Any


@unit("demo-read", revision=1, interface_version=1, date="d", text="t", by="XX")
def _build(u: Any) -> _Io:
    feed = u.terminal_strip("X1", "DEMO-TB-2.5-TWIN").run("24V", 4, bridged=True, interface=True)
    fr.series(feed[1].inner, u.device("H1", "DEMO-LAMP-24").lamp[1])  # by hand
    fr.series(feed, u.device("H2", "DEMO-LAMP-24").lamp[1])  # a fill
    return _Io(feed)


def test_the_kept_counts_equal_a_whole_count_after_each_step_and_read_each_conductor_once(monkeypatch) -> None:
    read: list[int] = []
    monkeypatch.setattr(_unit_strip, "wired_inside_outside", lambda v: read.append(len(conductors(v))) or wired_inside_outside(v))
    d = design(fransys_parts.load("demo_parts"), location="CAB")
    x1 = d.add(_build, "U1").feed
    read.clear()
    g = [d.device(f"G{n}", "DEMO-LAMP-24").lamp for n in (1, 2, 3)]
    run = d.terminal_strip("X2", "DEMO-TB-2.5-TWIN").run("0V", bridged=True)
    for a, b in ((x1, g[0][1]), (g[0][2], run), (x1[3].outer, g[1][1]), (g[1][2], run), (x1, g[2][1])):
        fr.series(a, b)  # a container's take, a fill, a hand wire, a fill that bridges, a take
        assert _unit_strip._boundary_reading(d._ledger)[:2] == wired_inside_outside(draft_view(d._ledger._engine._design._draft))
    assert sum(read) == len(conductors(draft_view(d._ledger._engine._design._draft)))
