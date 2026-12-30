"""Stage 6 route_pages: the wires of whole pages, cross-links, refusals and the invariants."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from options_fixtures import core_options

import fransys_layout.core.route as route_module
from fransys_layout.core import Box, PinRef, PlacementProblem, Size
from fransys_layout.core.flow_values import Attach, Cell, Column, CrossLink, Fan, Lane
from fransys_layout.core.junctions import page_junctions
from fransys_layout.core.occupancy import cells_between
from fransys_layout.core.outputs import Placed, Routes, Trunk, Wire
from fransys_layout.core.route import _links_here, route_page, route_pages
from fransys_layout.core.route_counts import collinear, demand
from fransys_layout.core.route_env import lost_key
from fransys_layout.core.route_fixed import Laid

from .conftest import MARKERS
from .cut_fixtures import elem
from .cycle_fixtures import ring_problem
from .pipeline_fixtures import cut_of, placed_of, routed_of, with_annexes
from .place_fixtures import card_with_coils, row_group_three
from .route_fixtures import (
    by_bundle,
    envs_of,
    link_across_box,
    link_env,
    net_points,
    pin_reached,
    reversing_pair,
    three_end_env,
    two_links_one_gap,
)

if TYPE_CHECKING:
    from fransys_layout.core.route_env import RouteEnv

PLANTED = {
    "card": card_with_coils,
    "ring": link_across_box,
    "two-rings": two_links_one_gap,
    "bundles": reversing_pair,
    "row-group": lambda: with_annexes(row_group_three("g"), core_options(marker_boxes=frozendict(MARKERS))),
}


@pytest.fixture(params=sorted(PLANTED))
def planted(request: pytest.FixtureRequest) -> PlacementProblem:
    return PLANTED[request.param]()


def all_wires(routes: Routes) -> list[Wire]:
    return [w for page in routes.pages for w in page.wires]


def test_every_conductor_end_is_the_end_of_a_wire_of_its_net(planted: PlacementProblem) -> None:
    reached = pin_reached(by_bundle(routed_of(planted), planted), placed_of(planted), planted)
    assert {(r.sym, r.pin) for pair in planted.facts.far_ends for r in pair} <= reached


def test_nothing_is_refused_on_the_planted_pages(planted: PlacementProblem) -> None:
    routes = routed_of(planted)
    assert (routes.failed, routes.findings) == ((), ())


def test_no_two_nets_share_a_collinear_run(planted: PlacementProblem) -> None:
    routes = routed_of(planted)
    assert all(collinear(page.wires) == 0 for page in routes.pages)


def test_route_pages_twice_gives_equal_routes(planted: PlacementProblem) -> None:
    assert routed_of(planted) == routed_of(planted)


def test_every_map_of_a_routed_page_env_is_frozen(monkeypatch: pytest.MonkeyPatch) -> None:
    """FS-2: the eleven maps of each env `route_page` reads are frozendicts, so writing one raises (`options` is not covered)."""
    seen: list[RouteEnv] = []
    real = route_module.route_page
    monkeypatch.setattr(route_module, "route_page", lambda env, fixed: (seen.append(env), real(env, fixed))[1])
    prob, opts = link_across_box(), core_options(marker_boxes=frozendict(MARKERS))
    route_pages(placed_of(prob, opts), cut_of(prob, opts), prob, opts, Laid())
    maps = ("placed", "net_of", "net_pins", "fans", "sides", "blocked_ends", "legs", "leg_lines", "runs", "standing", "splits")
    assert seen
    assert {(m, type(getattr(e, m))) for e in seen for m in maps} == {(m, frozendict) for m in maps}
    with pytest.raises(TypeError):
        seen[0].net_of[PinRef("x", "p")] = "n"  # ty: ignore[invalid-assignment] -- the refusal is the case


def test_demand_has_one_row_per_gap_and_the_page_counts_match_the_wires(
    planted: PlacementProblem,
) -> None:
    placement = placed_of(planted)
    routes = routed_of(planted)
    for pg, page in zip(placement.pages, routes.pages, strict=True):
        assert [d.gap for d in page.demand] == [g.id for g in pg.gaps]
        assert page.demand == demand(page.wires, pg.gaps)


def test_an_open_end_draws_nothing() -> None:
    """card_with_coils has open feet: only the three box wires are drawn."""
    wires = all_wires(routed_of(card_with_coils(3)))
    assert len(wires) == 3
    assert {w.kind for w in wires} == {"straight"}


def test_a_ring_is_closed_by_one_routed_net_whose_ends_are_its_pins() -> None:
    prob = link_across_box()
    routes = routed_of(prob)
    placement = placed_of(prob)
    ends = {end for pts in net_points(routes, "n3") for end in (pts[0], pts[-1])}
    pins = {(q.x, q.y) for pg in placement.pages for p in pg.placed for q in p.pin_xy}
    assert ends & pins
    assert {w.kind for w in all_wires(routes) if w.net == "n3"} == {"routed"}


def test_a_page_wider_than_the_page_routes_without_an_index_error() -> None:
    """Stage 5 reports a row wider than the page; the A* map is sized from the footprints."""
    base = ring_problem()
    wide = tuple(elem("a", 1500) if s.id == "a" else s for s in base.symbols)
    prob = replace(base, symbols=wide)
    placement = placed_of(prob)
    routes = routed_of(prob)
    right = max(p.footprint.x + p.footprint.w for pg in placement.pages for p in pg.placed)
    assert right > prob.area.w
    assert any(w.kind == "routed" for w in all_wires(routes))


def test_a_boxed_in_link_is_refused_with_no_wire_and_the_others_still_route() -> None:
    (env,) = envs_of(link_across_box())
    wall = Box(0, 220, 2000, 180)  # below every footprint: it boxes in n3 (its exit cell at y 224) and none of the gap wires
    placed = {**env.placed, "wall": Placed("wall", 1, 0, 0, "R0", wall, wall, ())}
    page, failed, _ = route_page(replace(env, placed=frozendict(placed)))
    assert [r.net for r in failed] == ["n3"]
    assert len(failed[0].ends or ()) == 3  # every end of the link, R1318 Q2
    assert not [w for w in page.wires if w.net == "n3"]
    assert {w.net for w in page.wires} >= {"n1", "n2", "n4", "n5"}


@pytest.mark.parametrize(("ink", "wired"), [("", set()), ("ab", {"a", "b"}), ("ab bc", {"a", "b", "c"})])
def test_a_links_ends_here_get_a_wire_only_where_the_cut_ink_joins_them(ink: str, wired: set[str]) -> None:
    """layout-0634: the three ends of a referenced net are wired along the ink pairs alone, and left unwired where the ink joins none."""
    pairs = frozenset((PinRef(x, "p"), PinRef(y, "p")) for x, y in ink.split())
    page, failed, _ = route_page(replace(three_end_env(), referenced=frozenset({"t"}), ink=pairs))
    ends = {xy for w in page.wires if w.net == "t" for xy in (w.points[0], w.points[-1])}
    assert failed == ()
    assert {s for s, xy in {"a": (40, 40), "b": (200, 40), "c": (120, 40)}.items() if xy in ends} == wired


def test_a_link_end_on_the_other_pin_of_a_through_cell_is_joined_by_the_conductor_on_that_pin() -> None:
    """layout-0635: the ink pair stands on a.q, the link end on a.p; the cell's through pair joins them, so b is wired to a."""
    pair, nets = frozenset({(PinRef("a", "q"), PinRef("b", "p"))}), {PinRef("a", "p"): "t", PinRef("a", "q"): "t"}
    column = Column("c", (Lane((Cell("a", "R0", "p", "q"),), 0),), (), (), 0, 0)
    env = replace(three_end_env(), ink=pair, net_of=frozendict(nets), columns=(column,))
    assert [[a.pin.sym for a in ln.ends] for ln in _links_here(env)] == [["a", "b"]]
    assert not _links_here(replace(env, columns=()))


def test_one_ink_part_is_wired_once_across_the_two_links_of_a_net() -> None:
    """R7071: a is in one link of the net, b and c in another; the ink conductor a-b crosses the two, so it is wired."""
    a, b, c = (Attach(None, 0, 0, PinRef(s, "p"), net="t") for s in "abc")
    env = replace(three_end_env(), ink=frozenset({(a.pin, b.pin)}), cross_links=(CrossLink("t", (a,)), CrossLink("t", (b, c))))
    assert [[x.pin.sym for x in ln.ends] for ln in _links_here(env)] == [["a", "b"]]


def _end_beside_a_trunk_env(*, ink: str, trunked: bool = True) -> RouteEnv:
    """A link (a, b); a's ink part also holds c, which the fan trunk draws, and b stands alone in its part."""
    env = link_env({"a": (40, 40, "S"), "b": (200, 40, "S"), "c": (120, 40, "S")}, {"t": ("a", "b")})
    fan = Fan("f", ("t",), (Attach(None, 0, 0, PinRef("c", "p"), net="t"),), (), None, 1, "S")
    trunks = (Trunk("f", 1, 100, 40, 200, 1, 0, ((40, 200),), step=8),) if trunked else ()
    pairs = frozenset((PinRef(x, "p"), PinRef(y, "p")) for x, y in ink.split())
    return replace(env, bands=((16, 64),), fans=frozendict({"f": fan}), trunks=trunks, ink=pairs)


@pytest.mark.parametrize(
    ("ink", "trunked", "joined_ends"),
    [("ac", True, [["a", "c"]]), ("", True, []), ("ac", False, []), ("aa", True, [])],
    ids=["kept", "no-ink-pair", "trunk-absent", "same-symbol"],
)
def test_a_link_end_alone_in_its_ink_part_joins_the_pin_a_trunk_draws_there(ink: str, *, trunked: bool, joined_ends: list[list[str]]) -> None:
    """R4582: the fan trunk draws c but lacks a; the ink conductor a-c is the link's wire, not dropped as a part of one end."""
    env = _end_beside_a_trunk_env(ink=ink, trunked=trunked)
    assert [[a.pin.sym for a in ln.ends] for ln in _links_here(env)] == joined_ends


def test_two_ink_parts_of_one_net_share_no_cell() -> None:
    """layout-0635: parts of a net are foreign wires to each other on the map, so the second never runs along the first."""
    pins = {"a": (40, 40, "S"), "b": (200, 40, "S"), "c": (80, 40, "S"), "d": (160, 40, "S")}
    env = link_env(pins, {"t": ("a", "b", "c", "d")})
    pairs = frozenset({(PinRef("a", "p"), PinRef("b", "p")), (PinRef("c", "p"), PinRef("d", "p"))})
    page, failed, _ = route_page(replace(env, bands=((16, 64),), ink=pairs))
    first, second = ([w for w in page.wires if w.net == "t" and {w.points[0], w.points[-1]} & {p}] for p in ((40, 40), (80, 40)))
    cells = [{c for w in ws for a, b in zip(w.points, w.points[1:], strict=False) for c in cells_between(a, b, 8)} for ws in (first, second)]
    assert failed == ()
    assert first
    assert second
    assert not cells[0] & cells[1]


def test_route_pages_is_the_public_entry_and_matches_the_stage_functions() -> None:
    prob = link_across_box()
    cut = cut_of(prob)
    placement = placed_of(prob)
    routes = route_pages(
        placement,
        cut,
        prob,
        core_options(
            marker_boxes=frozendict(MARKERS),
        ),
    )
    assert routes == routed_of(prob)


def test_the_route_grid_spans_the_content_box_not_the_drawn_extent() -> None:
    """A wire may pass below everything drawn: the grid is the box the caller passes (R424)."""
    opts = core_options(
        marker_boxes=frozendict(MARKERS),
        spare_cells=0,
    )
    env = link_env({"a": (40, 40, "S"), "b": (200, 40, "S")}, {"x": ("a", "b")}, opts)
    wall = Box(80, 0, 40, 64)
    placed = {**env.placed, "wall": Placed("wall", 1, 80, 0, "R0", wall, wall, ())}
    page, failed, _ = route_page(replace(env, placed=frozendict(placed), area=Size(320, 200)))
    assert failed == ()
    assert max(y for w in page.wires if w.net == "x" for _, y in w.points) >= 64


def test_route_page_writes_the_dots_of_its_wires() -> None:
    """R535 H10: `PageRoutes.dots` is the page's junctions, over the wires it returns."""
    env = three_end_env()
    page = route_page(env)[0]
    assert page.dots == page_junctions(env, page.wires)[0]
    assert page.dots


def test_a_boxed_in_three_end_link_is_refused_with_all_three_ends() -> None:
    env = three_end_env()
    wall = Box(100, 0, 40, 400)
    placed = {**env.placed, "wall": Placed("wall", 1, 0, 0, "R0", wall, wall, ())}
    _, failed, _ = route_page(replace(env, placed=frozendict(placed)))
    assert [r.net for r in failed] == ["t"]
    assert {p.sym for p in failed[0].ends or ()} == {"a", "b", "c"}


def test_a_link_end_joins_the_trunk_pin_through_an_undrawn_intermediate_pin() -> None:
    """ROUTE-LINKS-MULTIHOP: ink a-x and x-c, x on no trunk: a and c are one conductor, so a's wire joins c."""
    env = _end_beside_a_trunk_env(ink="ax xc")
    assert [[a.pin.sym for a in ln.ends] for ln in _links_here(env)] == [["a", "c"]]


def test_a_link_end_does_not_join_a_pin_of_another_nets_trunk() -> None:
    """ROUTE-LINKS-MULTIHOP: the ink part beside a holds c of net u, which the trunk draws; a is net t's, so it joins nothing."""
    env = _end_beside_a_trunk_env(ink="ax xc")
    fan = Fan("f", ("u",), (Attach(None, 0, 0, PinRef("c", "p"), net="u"),), (), None, 1, "S")
    assert not _links_here(replace(env, fans=frozendict({"f": fan})))


def test_a_lost_row_wrapped_link_is_withheld() -> None:
    """LOST-LINK-WITHHELD: a fan with ends in two rows is a link until its key is in `env.lost`."""
    a, b = (Attach(None, 0, 0, PinRef(s, "p"), net="t") for s in "ab")
    env = link_env({"a": (40, 40, "S"), "b": (40, 200, "S")}, {})
    env = replace(
        env, bands=((16, 64), (176, 224)), fans=frozendict({"f": Fan("f", ("t",), (a,), (b,), None, 1, "S")}), ink=frozenset({(a.pin, b.pin)})
    )
    assert [ln.net for ln in _links_here(env)] == ["t"]
    assert not _links_here(replace(env, lost=frozenset({lost_key("t", (a.pin, b.pin))})))
