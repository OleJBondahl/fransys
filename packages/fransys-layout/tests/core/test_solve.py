"""`solve` runs the stages in E11's order (layout-0296): IS.1 pure, IS.8 order, IS.9 trade."""

from __future__ import annotations

import dataclasses
from typing import Any

import pytest
from options_fixtures import core_options

import fransys_layout.core.route_loop as loop_stage
from fransys_layout.core.route import route_pages
from fransys_layout.core.solve import solve
from fransys_layout.core.text_markers import placed_marks
from fransys_layout.core.values import PinRef
from fransys_layout.core.widen import route_round
lazy from fransys_layout.core import PlacementProblem, Size

from . import text_fixtures
from .conftest import MARKERS
from .cycle_fixtures import ring_problem
from .pipeline_fixtures import solved_of
from .solve_fixtures import ring_beside_a_tall_chain, tag_on_the_wire
from .test_invariants import check_marker_cells, check_trade

PLANTS = {
    "ring": ring_problem,
    "ring_beside_a_tall_chain": ring_beside_a_tall_chain,
    "tag_chain": text_fixtures.tag_chain,
    "paged_hub": text_fixtures.paged_hub,
    "unit_boundary_stubs": text_fixtures.unit_boundary_stubs,
}


@pytest.fixture(params=sorted(PLANTS))
def planted(request: pytest.FixtureRequest) -> PlacementProblem:
    return PLANTS[request.param]()


def test_solve_is_pure(planted: PlacementProblem) -> None:
    opts = core_options(
        marker_boxes=MARKERS,
    )
    assert solve(planted, opts) == solve(planted, opts)


def test_a_routed_wire_passes_no_marker_cell_on_the_planted_problems(
    planted: PlacementProblem,
) -> None:
    layout = solved_of(planted)
    assert (
        check_marker_cells(
            layout.routes,
            layout.annotations.markers,
            core_options(
                marker_boxes=MARKERS,
            ),
        )
        == []
    )


def test_the_wire_bends_round_a_planned_tag() -> None:
    prob, cut, placement, opts = tag_on_the_wire()
    bare = route_pages(placement, cut, prob, opts)
    marks = placed_marks(cut, placement, prob, opts, {})[0]
    assert [m for m in marks if m.net == "x9"], "the plant plans a tag x9"
    # control: with no obstacle the routed wire runs through the tag's box, so the plant bites
    assert check_marker_cells(bare, marks, opts)
    rnd = route_round(cut, placement, prob, opts)
    assert rnd.markers == marks
    assert rnd.refs == ()
    assert check_marker_cells(rnd.routes, rnd.markers, opts) == []
    routes = rnd.routes
    assert {w.net for p in routes.pages for w in p.wires if w.kind == "routed"} == {"n3"}


def test_the_markers_are_marked_before_each_route_and_never_after_widen(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    order: list[str] = []
    real_mark, real_route = loop_stage.placed_marks, loop_stage.route_pages

    def mark(*args: Any) -> Any:
        order.append("mark")
        return real_mark(*args)

    def route(*args: Any) -> Any:
        order.append("route")
        return real_route(*args)

    monkeypatch.setattr(loop_stage, "placed_marks", mark)
    monkeypatch.setattr(loop_stage, "route_pages", route)
    solved_of(ring_beside_a_tall_chain())
    assert order[:2] == ["mark", "route"]
    assert order[-1] == "route"
    assert order.count("mark") == order.count("route")


def test_the_router_trades_as_the_scorer_does_on_the_defaults() -> None:
    assert check_trade(core_options()) == []


def test_the_trade_check_names_a_penalty_that_drifts() -> None:
    (msg,) = check_trade(
        core_options(
            crossing_penalty=1,
        )
    )
    assert "crossing_penalty" in msg


def test_a_symbol_in_a_row_wider_than_the_page_is_laid_narrow_once_and_the_solve_ends() -> None:
    """R2250: each symbol with a narrow view in an over-wide row takes it; a narrow view never goes back, so the loop ends."""
    plain = ring_problem()
    opts = core_options(marker_boxes=MARKERS)
    assert solve(plain, opts).narrow == frozenset()
    room = 59  # one symbol's row is 60 wide: a page this wide holds no row of any symbol
    page = dataclasses.replace(plain, area=Size(room + 2 * opts.margin.w, plain.area.h))
    two = dataclasses.replace(page, symbols=tuple(dataclasses.replace(s, narrow=s) for s in page.symbols))
    layout = solve(two, opts)
    assert layout.narrow == {s.id for s in two.symbols}
    assert solve(two, opts) == layout


def test_a_pin_is_wired_only_where_a_wire_or_a_marker_reaches_it(planted: PlacementProblem) -> None:
    """V1: a net's pin that no wire piece and no marker reaches draws no lead."""
    layout = solved_of(planted)
    reached = {p for r in layout.routes.pages for piece in r.pieces for p in piece} | {m.end for m in layout.annotations.markers}
    nets = {r: n for n_ in planted.nets for r in n_.pins for n in [n_.id]}
    ends = {(r.page, w.net, xy) for r in layout.routes.pages for w in r.wires for xy in (w.points[0], w.points[-1])}
    reached |= {
        PinRef(p.sym, q.pin)
        for pg in layout.placement.pages
        for p in pg.placed
        for q in p.pin_xy
        if (pg.page, nets.get(PinRef(p.sym, q.pin)), (q.x, q.y)) in ends
    }
    anchored = {a.pin for a in planted.anchors}
    assert {p for (_, p), _ in layout.wired} <= reached | anchored


@pytest.mark.rule("ROOM-BEFORE-OVERLAP")
@pytest.mark.parametrize(
    "case",
    [
        pytest.param(
            test_a_symbol_in_a_row_wider_than_the_page_is_laid_narrow_once_and_the_solve_ends, marks=pytest.mark.rule("NARROW-VIEW"), id="NARROW-VIEW"
        ),
    ],
)
def test_narrow_view(case) -> None:
    """Class test of NARROW-VIEW: an over-wide row's symbol takes its narrow view and keeps it."""
    case()
