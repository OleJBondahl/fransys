"""ROUTE-FIX D: k-end trees, windows, obstacles, wanted demand, per-net crossings and rises."""

from __future__ import annotations

from dataclasses import replace
from itertools import pairwise

import pytest
from options_fixtures import core_options

from fransys_layout.core import Box, PinRef
from fransys_layout.core.clearance import Keep, KeepKind
from fransys_layout.core.flow_values import Attach, CrossLink, Fan
from fransys_layout.core.occupancy import Occupancy, cells_between
from fransys_layout.core.outputs import Gap, Refused, Trunk, Wire
from fransys_layout.core.route import _grid, route_page, route_pages
from fransys_layout.core.route_astar import Leg, astar
from fransys_layout.core.route_counts import collinear, demand
from fransys_layout.core.route_env import route_envs
from fransys_layout.core.route_tree import _meet, _meets, end_anchors, on_segment, rise_wire, tree
from fransys_layout.core.route_trunk import trunk_wires

from .pipeline_fixtures import cut_of, placed_from
from .route_fixtures import jog_stair, link_env, row_wrap_env
from .test_route_astar import Lcg

STEP = 8


def _cells(wires: tuple[Wire, ...]) -> set[tuple[int, int]]:
    return {c for w in wires for a, b in pairwise(w.points) for c in cells_between(a, b, STEP)}


def test_astar_ends_on_the_nearest_target_cell() -> None:
    grid = Occupancy(12, 7, STEP)
    leg = Leg("n", (0, 3), (11, 3), targets=frozenset({(5, 0), (5, 6)}))
    path = astar(
        grid,
        leg,
        core_options(),
    )
    assert path is not None
    assert path[-1] in {(5, 0), (5, 6)}


def test_a_three_end_tree_is_one_connected_set_of_routed_wires() -> None:
    from .route_fixtures import three_end_env

    wires = route_page(three_end_env())[0].wires
    assert len(wires) == 2
    assert all(w.net == "t" for w in wires)


def test_route_pages_obstacles_keep_every_wire_cell_out_of_the_boxes() -> None:
    env = link_env({"a": (40, 40, "E"), "b": (120, 40, "W")}, {"x": ("a", "b")})
    box = Box(64, 24, 16, 32)
    free, held = (
        route_page(env)[0].wires,
        route_page(replace(env, obstacles=(Keep("", box, KeepKind.MARKER, "M"),)))[0].wires,
    )
    inside = {(i, j) for i in range(8, 10) for j in range(3, 7)}
    assert _cells(free) & inside
    assert not _cells(held) & inside


def test_route_envs_carry_the_obstacles_of_route_pages() -> None:
    prob = jog_stair()
    cut = cut_of(prob)
    placement = placed_from(
        cut,
        prob,
        core_options(),
    )
    keep = Keep("", Box(0, 0, 8, 8), KeepKind.MARKER, "M")
    assert all(
        e.obstacles == (keep,)
        for e in route_envs(
            placement,
            cut,
            prob,
            core_options(),
            (keep,),
        )
    )
    assert route_pages(
        placement,
        cut,
        prob,
        core_options(),
    ) == route_pages(
        placement,
        cut,
        prob,
        core_options(),
    )


def test_demand_is_read_from_the_footprint_only_routes() -> None:
    """Two links whose verticals both want the gap count 2 tracks, though the final routes use 1."""
    pins = {"a1": (32, 64, "E"), "a2": (40, 40, "E"), "b1": (64, 88, "W"), "b2": (88, 104, "W")}
    env = link_env(pins, {"n1": ("a1", "b1"), "n2": ("a2", "b2")})
    gap = Gap("g", 1, "L", "R", 36, 64, 1)
    env = replace(env, gaps=(gap,), bands=((0, 120),))
    page, _, _ = route_page(env)
    assert page.demand[0].tracks == 2
    assert demand(page.wires, env.gaps)[0].tracks == 1  # kills: demand read from final routes
    widened = replace(env, gaps=(replace(gap, tracks=page.demand[0].tracks),))
    assert collinear(route_page(widened)[0].wires) == 0


def _rise_env():
    env = link_env({"p": (40, 16, "S"), "f": (40, 40, "N")}, {})
    fan = Fan("f1", ("n",), (Attach(None, 0, 0, PinRef("p", "p"), net="n"),), (), None, 1, "S")
    trunk = Trunk("f1", 1, 72, 24, 80, 1, 0, ((24, 80),), step=STEP)
    return replace(env, fans=frozendict({"f1": fan}), trunks=(trunk,), bands=((0, 96),)), trunk


def test_a_drop_through_a_foreign_body_becomes_a_rise_routed_around_it() -> None:
    env, trunk = _rise_env()
    drawn = trunk_wires(env, trunk)
    assert len(drawn.rises) == 1
    wire = rise_wire(env, _grid(env, drawn.wires), drawn.rises[0])
    assert wire is not None
    assert wire.points[0] == (40, 16)
    assert wire.points[-1][1] == 72  # on the lane line, where it first meets the trunk
    assert trunk.x0 <= wire.points[-1][0] <= trunk.x1
    assert not _cells((wire,)) & _cells_of_box(env.placed["f"].footprint)


def _cells_of_box(box: Box) -> set[tuple[int, int]]:
    return {(i, j) for i in range(box.x // STEP, -(-(box.x + box.w) // STEP)) for j in range(box.y // STEP, -(-(box.y + box.h) // STEP))}


def test_wanted_demand_is_what_the_links_want_alone_not_what_the_second_route_left() -> None:
    """Both links want column 48 alone, so two nets want one column: 2 tracks (R391); the second then detours to 72."""
    pins = {"a1": (40, 24, "E"), "a2": (40, 16, "E"), "b1": (56, 56, "W"), "b2": (56, 72, "W")}
    env = link_env(pins, {"n1": ("a1", "b1"), "n2": ("a2", "b2")})
    env = replace(env, gaps=(Gap("g", 1, "L", "R", 36, 76, 1),), bands=((0, 120),))
    page = route_page(env)[0]
    assert page.demand[0].tracks == 2
    assert demand(page.wires, env.gaps)[0].tracks == 2  # the detour to 72 keeps two columns


def test_a_rise_that_finds_no_path_is_lost_and_draws_no_wire() -> None:
    env, trunk = _rise_env()
    env = replace(env, obstacles=(Keep("", Box(24, 56, 64, 32), KeepKind.MARKER, "M"),))
    drawn = trunk_wires(env, trunk)
    assert rise_wire(env, _grid(env, drawn.wires), drawn.rises[0]) is None
    page, nets, findings = route_page(env)
    assert findings == ()
    assert nets == (Refused("n", (PinRef("p", "p"),)),)
    assert not any(w.net == "n" and w.kind == drawn.rises[0].drawn_as for w in page.wires)


@pytest.mark.parametrize(("width", "tee_x", "ends_at_y"), [(32, None, 72), (64, None, None), (64, 67, None)])
def test_a_sealed_rise_ends_only_on_the_wire_of_its_net_joined_to_its_trunk(width: int, tee_x: int | None, ends_at_y: int | None) -> None:
    """R6522: a stray piece never ends the rise, nor does a joined run off the grid, where no cell stands on it; then the rise is lost."""
    env, trunk = _rise_env()
    env = replace(env, obstacles=(Keep("", Box(24, 56, width, 32), KeepKind.MARKER, "M"),))
    drawn = trunk_wires(env, trunk)
    more = [Wire("n", 1, ((64, 24), (96, 24)), "routed")] if tee_x is None else [Wire("n", 1, ((tee_x, 24), (tee_x, 72)), "routed")]
    wire = rise_wire(env, _grid(env, (*drawn.wires, *more)), drawn.rises[0])
    assert (wire.points[-1][1] if wire else None) == ends_at_y


def test_a_row_wrapped_fan_with_a_trunk_is_not_also_a_routed_link() -> None:
    env = replace(row_wrap_env(), ink=frozenset({(PinRef("a", "p"), PinRef("z", "p"))}))
    assert any(w.kind == "routed" for w in route_page(env)[0].wires)
    trunked = replace(env, trunks=(Trunk("f:x", 1, 72, 40, 104, 1, 0, ((40, 104),), step=STEP),))
    assert not any(w.kind == "routed" for w in route_page(trunked)[0].wires)


@pytest.mark.rule("REFERENCE-PAIR")
def test_an_inked_two_pin_piece_across_rows_is_wired_though_its_net_is_referenced_elsewhere() -> None:
    """CUTNET-INK-FOLLOW R4985: the ink joins a and z, so a stub on the net's other conductor does not drop their wire."""
    env = replace(row_wrap_env(), referenced=frozenset({"x"}))
    assert not any(w.kind == "routed" for w in route_page(env)[0].wires)
    inked = replace(env, ink=frozenset({(PinRef("a", "p"), PinRef("z", "p"))}))
    assert any(w.kind == "routed" for w in route_page(inked)[0].wires)


def _own_coil(box: Box):
    """The rise env with f out of the way and p's own body and footprint set to `box`."""
    env, trunk = _rise_env()
    p = env.placed["p"]
    placed = {"p": replace(p, body=box, footprint=box), "f": replace(env.placed["f"])}
    far = Box(200, 200, 8, 8)
    placed["f"] = replace(placed["f"], body=far, footprint=far)
    return replace(env, placed=frozendict(placed)), trunk


def test_a_drop_crossing_its_own_coil_to_a_far_pin_is_a_rise() -> None:
    """R534: the own exemption is the pin point; a drop through the coil it leaves is a hit."""
    env, trunk = _own_coil(Box(32, 8, 16, 40))
    assert len(trunk_wires(env, trunk).rises) == 1


def test_a_drop_ending_on_its_own_pin_at_the_body_edge_is_straight() -> None:
    """R534: a drop leaving its pin on the body edge touches the body in that point only."""
    env, trunk = _own_coil(Box(32, 8, 16, 8))
    drawn = trunk_wires(env, trunk)
    assert drawn.rises == ()
    assert [w.points for w in drawn.wires if w.kind != "trunk"] == [((40, 16), (40, 72))]


def test_a_standing_label_closes_its_box_to_the_router_edges_too() -> None:
    """T2: the grid holds each label as a keep; a wire along its edge is an OVERLAP, so its edge cells are hard (REF-AT-SPLIT)."""
    env, _ = _rise_env()
    box = Box(64, 40, 24, 16)
    inner = Box(box.x + STEP, box.y + STEP, STEP, STEP)
    cell = (inner.x // STEP, inner.y // STEP)
    assert cell not in _grid(env, ()).hard
    grid = _grid(env, (), (Keep("", box, KeepKind.TEXT, "S1:text"),))
    assert cell in grid.hard
    assert ((box.x + box.w) // STEP, (box.y + box.h) // STEP) in grid.hard
    assert ((box.x - STEP) // STEP, box.y // STEP) not in grid.hard


def _label_on(env, end: tuple[int, int], fixed: tuple[Wire, ...] = ()) -> Occupancy:
    """The page's map with a standing label one cell wide on the grid point `end`."""
    grid = _grid(env, fixed)
    grid.mark_text(Box(end[0], end[1], STEP, STEP))
    return grid


def test_a_link_whose_anchor_run_meets_a_label_is_lost_and_one_that_does_not_is_laid() -> None:
    """layout-0582: the anchor run is tested against label cells; the free pair is routed, the blocked one is None."""
    env = link_env({"a1": (24, 40, "E"), "a2": (200, 40, "W")}, {"A": ("a1", "a2")})
    link = env.cross_links[0]
    assert tree(env, _grid(env, ()), link) is not None
    assert tree(env, _label_on(env, end_anchors(env, link)[0][1][-1]), link) is None


def test_a_rise_whose_anchor_run_meets_a_label_is_lost_and_one_that_does_not_is_laid() -> None:
    env, trunk = _rise_env()
    drawn = trunk_wires(env, trunk)
    pin = env.placed[drawn.rises[0].pin.sym].footprint
    assert rise_wire(env, _grid(env, drawn.wires), drawn.rises[0]) is not None
    assert rise_wire(env, _label_on(env, (drawn.rises[0].start[0], pin.y + pin.h + STEP), drawn.wires), drawn.rises[0]) is None


def test_an_end_that_already_stands_on_the_tree_is_no_wire() -> None:
    """ROUTE-ONE-POINT: a tap on a held cell (its anchor run one repeated point) joins by the junction; every wire has two points."""
    env = link_env({"a1": (24, 40, "E"), "a2": (200, 40, "W")}, {"A": ("a1", "a2")})
    on_tree = ((96, 40), (96, 40))
    wires = tree(env, _grid(env, ()), env.cross_links[0], [*(a for _, a in end_anchors(env, env.cross_links[0])), on_tree])
    assert wires is not None
    assert len(wires) == 1
    assert all(len(w.points) >= 2 for w in wires)


@pytest.mark.rule("JOINTS")
def test_a_further_end_is_cut_where_it_first_meets_the_tree_so_it_runs_along_none() -> None:
    """KI-1530: A* ends at the held cell's origin, 3 short of the tree's corner; the last segment stops at the tree's first point instead."""

    tree_run = [(451, 665), (451, 672), (483, 672), (483, 665)]
    assert _meet([(515, 665), (515, 672), (480, 672)], [tree_run])[-1] == (483, 672)
    assert _meet([(515, 665), (515, 672), (460, 672)], [tree_run])[-1] == (483, 672)
    assert _meet([(515, 665), (515, 672), (440, 672)], [tree_run])[-1] == (483, 672)  # the run's first point, not the far one
    assert _meet([(515, 600), (515, 640)], [tree_run])[-1] == (515, 640)  # no tree on its way: unchanged


def _touch(a: tuple[tuple[int, int], tuple[int, int]], b: tuple[tuple[int, int], tuple[int, int]]) -> bool:
    """Whether two axis-aligned segments share a point."""
    return all(max(min(p[i], q[i]) for p, q in (a, b)) <= min(max(p[i], q[i]) for p, q in (a, b)) for i in (0, 1))


def _along(a: tuple[tuple[int, int], tuple[int, int]], b: tuple[tuple[int, int], tuple[int, int]]) -> bool:
    """Whether two segments of the same line overlap for more than a point."""
    return any(
        a[0][1 - i] == a[1][1 - i] == b[0][1 - i] == b[1][1 - i] and max(min(p[i], q[i]) for p, q in (a, b)) < min(max(p[i], q[i]) for p, q in (a, b))
        for i in (0, 1)
    )


def _one_tree(wires: tuple[Wire, ...], ends: list[tuple[int, int]]) -> bool:
    """Whether the wires are one connected set of segments, none runs along another wire, and every end lies on one of them."""
    segs = [(i, s) for i, w in enumerate(wires) for s in pairwise(w.points)]
    seen, todo = {0}, [0]
    while todo:
        cur = todo.pop()
        for j, s in segs:
            if j not in seen and any(_touch(s, t) for i, t in segs if i == cur):
                seen.add(j)
                todo.append(j)
    along = any(_along(s, t) for i, s in segs for j, t in segs if i < j)
    return len(seen) == len(wires) and not along and all(any(_touch(s, (e, e)) for _, s in segs) for e in ends)


@pytest.mark.rule("JOINTS")
def test_an_inner_tap_whose_run_lies_along_the_tree_is_no_wire_and_the_tree_stays_connected() -> None:
    """R4767: the guard's inner tap (1050, 208)-(1056, 208) of fallback case (2, 6) lay along the trunk; its run ended on the trunk, no tree point."""
    env = link_env({"a1": (24, 40, "E"), "a2": (200, 40, "W")}, {"A": ("a1", "a2")})
    anchors = [*(a for _, a in end_anchors(env, env.cross_links[0])), ((90, 40), (96, 40))]
    wires = tree(env, _grid(env, ()), env.cross_links[0], anchors)
    assert wires is not None
    assert len(wires) == 1
    assert _one_tree(wires, [a[0] for a in anchors])


@pytest.mark.rule("JOINTS")
def test_every_tree_over_random_anchors_and_obstacles_is_one_connected_set_or_none() -> None:
    """R4767, tier 1: over 300 seeded maps, a `tree()` that is not None joins every anchor's pin point in one connected set of wires."""
    made = 0
    for seed in range(300):
        rng = Lcg(seed)
        env = link_env({"a1": (24, 40, "E"), "a2": (200, 40, "W")}, {"A": ("a1", "a2")})
        boxes = tuple(
            Keep(
                "",
                Box(rng.randint(5, 22) * STEP, rng.randint(0, 12) * STEP, STEP * rng.randint(1, 3), STEP * rng.randint(1, 4)),
                KeepKind.MARKER,
                "M",
            )
            for _ in range(rng.randint(0, 4))
        )
        env = replace(env, obstacles=boxes)
        taps = []
        for _ in range(rng.randint(1, 3)):
            x, y = rng.randint(5, 22) * STEP, rng.choice((40, 40, rng.randint(0, 12) * STEP))
            taps.append(((x - 6, y), (x, y)) if rng.random() < 0.5 else ((x, y - 6), (x, y)))
        anchors = [*(a for _, a in end_anchors(env, env.cross_links[0])), *taps]
        wires = tree(env, _grid(env, ()), env.cross_links[0], anchors)
        if wires is not None:
            made += 1
            assert _one_tree(wires, [a[0] for a in anchors]), f"seed {seed}: {[w.points for w in wires]}"
    assert made >= 100


@pytest.mark.rule("JOINTS")
def test_a_further_end_is_wired_when_a_drop_only_touches_its_run_start() -> None:
    env = link_env({"a1": (24, 40, "E"), "a2": (200, 40, "W")}, {"A": ("a1", "a2")})
    link = env.cross_links[0]
    anchors = [((24, 40), (24, 32)), ((200, 40), (200, 32)), ((96, 40), (96, 32))]
    drops = (Wire(link.net, 1, ((24, 48), (24, 40)), "drop"), Wire(link.net, 1, ((96, 48), (96, 40)), "drop"))
    wires = tree(env, _grid(env, ()), link, anchors, drops)
    assert wires is not None
    assert any((96, 40) in w.points and (96, 32) in w.points for w in wires)


def test_a_segment_ending_at_the_run_start_is_no_meet() -> None:
    """R6197: the drop ((480,104),(480,96)) ends at the run's start (480,96) and crosses no further."""
    assert _meets((480, 96), ((480, 104), (480, 96)), 0, -1, 56) == []
    assert _meets((480, 96), ((424, 90), (424, 100)), 0, -1, 56) == [56]


def test_a_trunk_end_is_not_cut_at_another_taps_riser() -> None:
    """R6715: the riser of an inner tap lies on the run to the far end; the far tap stays on the tree."""
    env = link_env({}, {})
    anchors = [((x, 104),) for x in (184, 1024, 752, 480)]
    feet = {184: 112, 1024: 112, 752: 88, 480: 112}
    drops = tuple(Wire("n", 1, ((x, foot), (x, 104)), "drop") for x, foot in feet.items())
    wires = tree(env, Occupancy(160, 30, STEP), CrossLink("n", ()), anchors, drops)
    assert wires is not None
    assert all(any(on_segment(a[0], *seg) for w in wires for seg in pairwise(w.points)) for a in anchors), [w.points for w in wires]


def test_a_further_end_is_not_dropped_at_its_own_unjoined_drop() -> None:
    """R6715: the trunk detours round a box; the tap between its ends still gets its wire up to it."""
    env = link_env({}, {})
    grid = Occupancy(64, 30, STEP)
    grid.mark_box(Box(232, 104, 32, 32))
    anchors = [((x, 120),) for x in (64, 384, 168)]
    drops = tuple(Wire("n", 1, ((x, foot), (x, 120)), "drop") for x, foot in ((64, 64), (384, 64), (168, 128)))
    wires = tree(env, grid, CrossLink("n", ()), anchors, drops)
    assert wires is not None
    assert [w.points for w in wires[1:]] == [((168, 120), (168, 136))], [w.points for w in wires]
    assert any(on_segment((168, 136), *seg) for seg in pairwise(wires[0].points))


def _cycle_free(wires: list[Wire]) -> bool:
    group: dict[tuple[int, int], tuple[int, int]] = {}

    def top(c: tuple[int, int]) -> tuple[int, int]:
        return c if group.setdefault(c, c) == c else top(group[c])

    for w in wires:
        for a, b in pairwise(w.points):
            for u, v in pairwise(sorted(cells_between(a, b, STEP))):
                if top(u) == top(v):
                    return False
                group[top(u)] = top(v)
    return True


_STEPPED = ((200, 104), (232, 104), (232, 96), (296, 96), (296, 104), (360, 104))


@pytest.mark.rule("JOINTS")
@pytest.mark.parametrize(
    ("pieces", "ends"),
    [((_STEPPED,), (176, 368, 200)), ((((40, 104), (104, 104)), _STEPPED), (40, 360))],
    ids=["one-end-on-a-stepped-bus", "ends-on-two-pieces"],
)
def test_a_tree_grows_from_the_fixed_wires_its_ends_stand_on(pieces: tuple[tuple[tuple[int, int], ...], ...], ends: tuple[int, ...]) -> None:
    """BUS-DRAWN-TWICE: a leg that does not know the net's fixed wires rides past their step and closes a loop."""
    env = link_env({}, {})
    fixed = tuple(Wire("n", 1, points, "join") for points in pieces)
    anchors = [((x, 104),) for x in ends]
    wires = tree(env, _grid(env, fixed), CrossLink("n", ()), anchors)
    assert wires is not None
    assert _cycle_free([*fixed, *wires]), [w.points for w in wires]
    assert _one_tree((*fixed, *wires), [a[0] for a in anchors]), [w.points for w in wires]


@pytest.mark.rule("JOINTS")
def test_a_tree_with_two_ends_on_one_straight_fixed_wire_draws_it_once() -> None:
    """R7423: a straight piece two ends stand on is a bus; a leg between them runs along it."""
    env = link_env({}, {})
    fixed = (Wire("n", 1, ((40, 104), (360, 104)), "join"),)
    anchors = [((104, 104),), ((296, 104),), ((200, 40),)]
    wires = tree(env, _grid(env, fixed), CrossLink("n", ()), anchors)
    assert wires is not None
    assert _cycle_free([*fixed, *wires]), [w.points for w in wires]
    assert _one_tree((*fixed, *wires), [a[0] for a in anchors]), [w.points for w in wires]
