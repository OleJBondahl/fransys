"""`solve` lays again where an anchored outline missed; `solve_rounds` bounds it (POWER)."""

from __future__ import annotations

from dataclasses import replace
from importlib import import_module
from types import SimpleNamespace

import pytest
from options_fixtures import core_options

from fransys_layout.core.anchors import anchor_misses
from fransys_layout.core.outputs import Anchored, PagePlacement, Placements, Trunk
from fransys_layout.core.route import route_page
from fransys_layout.core.solve import solve
from fransys_layout.core.values import Anchor, Box, PinRef, Pose
lazy from fransys_layout.core import CoreLayout, Options, PlacementProblem

from .conftest import MARKERS
from .values_fixtures import problem


def _options(rounds: int) -> Options:
    return core_options(
        marker_boxes=frozendict(MARKERS),
        solve_rounds=rounds,
    )


def _problem() -> PlacementProblem:
    """The card K1 with a 16-wide outline 40 left of its N pin, which the first layout misses."""
    outline = Box(-40, 0, 16, 32)
    anchor = Anchor(PinRef("K1", "1"), (("N", Pose("R90", (-40, 0), outline, (-40, 0))),))
    return replace(problem(), anchors=(anchor,))


def _layout(rounds: int) -> CoreLayout:
    return solve(_problem(), _options(rounds))


def _misses(layout: CoreLayout) -> tuple[object, ...]:
    """The anchored outlines the layout leaves meeting a body, an outline or the frame."""
    return anchor_misses(layout.placement, layout.annotations.anchored, _problem(), _options(0))


@pytest.mark.rule("POWER")
def test_a_missed_outline_is_held_by_a_second_layout() -> None:
    assert _misses(_layout(3)) == ()


def test_a_set_built_again_routes_no_page_again() -> None:
    hung = import_module("fransys_layout.core.solve")._hung
    _layout(3)
    assert not route_page.cache_info().currsize  # `solve` leaves no page input behind
    hung(_problem(), _options(3))
    routed = route_page.cache_info().misses
    hung(_problem(), _options(3))
    assert route_page.cache_info().misses == routed < route_page.cache_info().hits + routed


@pytest.mark.rule("POWER")
@pytest.mark.parametrize(("trunk_y", "hits"), [(100, [["trunk"]]), (108, [])])
def test_an_anchor_port_on_a_trunk_line_misses(trunk_y: int, hits: list[list[str]]) -> None:
    """A lead that ends on a foreign trunk tees onto it; one clear of every lane line does not."""
    page = PagePlacement(1, (), (), (Trunk("F1", 1, trunk_y, 0, 200, 1, 0, ((0, 200),), step=8),), (), ())
    item = Anchored("K1", "1", 1, 50, 100, "R90", Box(42, 72, 16, 28), (50, 100), ((50, 108), (50, 100)))
    got = anchor_misses(Placements((page,)), (item,), _problem(), _options(0))
    assert [h for _, h in got] == hits


@pytest.mark.rule("POWER")
def test_a_pin_reached_only_by_an_anchored_lead_is_wired() -> None:
    """Its stubs draw only for a wired pin (symdef `leads`), so a stand lead must not stop short of the pin."""
    base = _problem()
    nets = tuple(replace(n, pins=tuple(r for r in n.pins if r != PinRef("K1", "1"))) for n in base.nets)
    wired = solve(replace(base, nets=nets), _options(0)).wired
    assert ((1, PinRef("K1", "1")), "") in wired
    assert PinRef("K1", "1") not in {r for n in nets for r in n.pins}


@pytest.mark.parametrize(("lost", "kept"), [(0, "second"), (1, "first")])
def test_a_second_layout_that_loses_more_conductors_is_refused(monkeypatch: pytest.MonkeyPatch, lost: int, kept: str) -> None:
    """It misses fewer anchors either way: a connection outranks a marker's place."""
    solving = import_module("fransys_layout.core.solve")  # the package exports the function under this name
    miss = (SimpleNamespace(sym="K1", pin="1"), ["body"])
    notes = SimpleNamespace(anchored=(), markers=())
    layouts = iter(
        [SimpleNamespace(placement=p, annotations=notes, routes=SimpleNamespace(failed=(0,) * n)) for p, n in (("first", 0), ("second", lost))]
    )
    monkeypatch.setattr(solving, "_solve", lambda *_: (next(layouts), None))
    monkeypatch.setattr(solving, "anchor_misses", lambda placement, *_: [miss] if placement == "first" else [])
    assert solving._hung(_problem(), _options(1))[0].placement == kept


@pytest.mark.parametrize(
    ("first", "leads", "second", "kept"),
    [(["marker"], 0, [], "first"), (["marker"], 1, [], "second"), (["body"], 0, ["marker", "marker"], "second")],
)
def test_a_round_is_for_a_refused_anchor_or_a_failed_lead(
    monkeypatch: pytest.MonkeyPatch, first: list[str], leads: int, second: list[str], kept: str
) -> None:
    solving = import_module("fransys_layout.core.solve")
    misses = {name: [(SimpleNamespace(sym="K1", pin="1"), [hit]) for hit in hits] for name, hits in (("first", first), ("second", second))}
    notes, lead = SimpleNamespace(anchored=(), markers=()), SimpleNamespace(ends=(1,))
    layouts = iter(
        [SimpleNamespace(placement=p, annotations=notes, routes=SimpleNamespace(failed=(lead,) * n)) for p, n in (("first", leads), ("second", 0))]
    )
    monkeypatch.setattr(solving, "_solve", lambda *_: (next(layouts), None))
    monkeypatch.setattr(solving, "anchor_misses", lambda placement, *_: misses[placement])
    assert solving._hung(_problem(), _options(1))[0].placement == kept
