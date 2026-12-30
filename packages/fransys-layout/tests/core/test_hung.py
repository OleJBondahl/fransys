"""`solve._hung`: which anchors room is held for in each round (R6804)."""

from __future__ import annotations

import importlib
from types import SimpleNamespace

from options_fixtures import core_options

from .conftest import MARKERS
from .values_fixtures import problem

home = importlib.import_module("fransys_layout.core.solve")  # `core.solve` the name is the function


def test_a_refused_miss_is_held_alone_and_marker_misses_get_no_round(monkeypatch) -> None:
    a, b, c = (SimpleNamespace(sym=s, pin="1") for s in "abc")
    refused, marked = (a, ["body"]), [(b, ["marker"]), (c, ["marker"])]
    # by what is held: the misses that are left, and the conductors the router gave up on
    laid = {frozenset(): ([refused, *marked], []), frozenset({("a", "1")}): (marked, [])}
    asked = []

    def stand_solve(held, *_):
        asked.append(held)
        laid_out = SimpleNamespace(placement=held, annotations=SimpleNamespace(anchored=(), markers=()), routes=SimpleNamespace(failed=laid[held][1]))
        return laid_out, None

    monkeypatch.setattr(home, "reserved", lambda _problem, _step, held=frozenset(): held)
    monkeypatch.setattr(home, "opening", lambda held, *_: held)
    monkeypatch.setattr(home, "_solve", stand_solve)
    monkeypatch.setattr(home, "anchor_misses", lambda placement, *_: laid[placement][0])

    kept, _ = home._hung(problem(), core_options(marker_boxes=MARKERS, solve_rounds=3))

    assert asked == [frozenset(), frozenset({("a", "1")})]
    assert kept.placement == {("a", "1")}
