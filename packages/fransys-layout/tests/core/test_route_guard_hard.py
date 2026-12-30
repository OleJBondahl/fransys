"""TRUNK-CLEAR item 3b (layout-0394): the guard reroutes a fixed wire that crosses a hard box.

No other net stands anywhere: only a footprint (or an obstacle) is crossed, which the net marks
of the grid never show. A wire ending in its own symbol's footprint is not a crossing.
"""

from __future__ import annotations

from dataclasses import replace
from itertools import pairwise

import pytest

from fransys_layout.core import Box, PinRef, Size, route_guard
from fransys_layout.core.clearance import Keep, KeepKind, own_end
from fransys_layout.core.flow_values import Attach, Fan
from fransys_layout.core.occupancy import Occupancy
from fransys_layout.core.outputs import PinXY, Placed, Refused, Trunk, Wire
from fransys_layout.core.route import route_page
from fransys_layout.core.route_env import Drawn, Rise, hard_keeps, lost_key
from fransys_layout.core.route_fixed import Fixed, fixed_page
from fransys_layout.core.route_guard import _meets, guard
from fransys_layout.core.route_tree import _joined, on_segment

from .route_fixtures import link_env
from .test_route_guard_off_grid import X, _env_and_grid

ACROSS = Wire("n", 1, ((496, 112), (776, 112)), "straight")  # through B's footprint (588..704)


def _crossed(env, grid, wire=ACROSS) -> Wire:
    return guard(env, grid, Drawn(wires=(wire,))).wires[0]


def _inside_footprint(w: Wire, box: Box) -> bool:
    return any(
        min(ax, bx) < box.x + box.w and max(ax, bx) > box.x and min(ay, by) < box.y + box.h and max(ay, by) > box.y
        for (ax, ay), (bx, by) in zip(w.points, w.points[1:], strict=False)
    )


def test_a_fixed_wire_through_a_foreign_footprint_is_rerouted() -> None:
    env, grid, (box_fp, _) = _env_and_grid()
    wire = _crossed(env, grid)
    assert wire.kind == "routed"
    assert wire.points[0] == (496, 112)
    assert wire.points[-1] == (776, 112)
    assert not _inside_footprint(wire, box_fp)


def _marker_env():
    env, grid, _ = _env_and_grid()
    marker = Box(296, 96, 48, 24)  # on the grid, so a wire can run along its edge
    env = replace(env, placed=frozendict(), obstacles=(Keep("", marker, KeepKind.MARKER, "M"),))
    grid = Occupancy(grid.cols, grid.rows, grid.step)
    grid.mark_box(marker, edge="closed")  # as `route._mark_fixed` marks an obstacle
    return env, grid


ON_REFERENCE = [
    ("straight", ((256, 112), (400, 112))),
    ("straight", ((256, 96), (400, 96))),  # along the box's edge
    ("join", ((256, 112), (400, 112))),
    ("drop", ((320, 80), (320, 160))),
    ("riser", ((320, 80), (320, 160))),
]


@pytest.mark.parametrize(("kind", "points"), ON_REFERENCE)
def test_a_fixed_wire_on_another_nets_reference_takes_a_free_way_round_it(kind, points) -> None:
    env, grid = _marker_env()
    (wire,) = guard(env, grid, Drawn(wires=(Wire("n", 1, points, kind),))).wires
    assert (wire.kind, wire.points[0], wire.points[-1]) == ("routed", points[0], points[-1])
    assert not route_guard._on_marker(env, wire, "n", hard_keeps(env))


@pytest.mark.parametrize(("kind", "points"), ON_REFERENCE)
def test_a_fixed_wire_on_a_reference_with_no_free_way_stays_as_drawn(kind, points) -> None:
    env, grid = _marker_env()
    grid.mark_box(Box(360, 0, 8, 320) if points[0][1] == points[-1][1] else Box(0, 136, 800, 8))
    wire = Wire("n", 1, points, kind)
    drawn = guard(env, grid, Drawn(wires=(wire,)))
    assert drawn.wires == (wire,)
    assert not drawn.findings


def test_a_trunk_through_a_marker_keep_is_returned_unchanged() -> None:
    env, grid = _marker_env()
    wire = Wire("n", 1, ((256, 112), (400, 112)), "trunk")
    assert guard(env, grid, Drawn(wires=(wire,))).wires == (wire,)


def test_a_wire_ending_at_its_own_markers_port_is_unchanged_and_unflagged() -> None:
    """The marker sits in B's footprint; the wire ends at its port, in B's own box."""
    env, grid, _ = _env_and_grid()
    marker = Keep("", Box(600, 100, 40, 24), KeepKind.MARKER, "B", "n")
    env = replace(env, net_pins=frozendict({"n": (PinRef("B", "1"),)}), obstacles=(marker,))
    wire = Wire("n", 1, ((496, 112), (620, 112)), "straight")
    assert own_end((620, 112), wire.points[-1])
    drawn = guard(env, grid, Drawn(wires=(wire,)))
    assert drawn.wires == (wire,)
    assert not drawn.findings


def test_a_wire_of_the_symbols_own_net_may_stand_in_its_footprint() -> None:
    env, grid, _ = _env_and_grid()
    env = replace(env, net_pins=frozendict({"n": (PinRef("B", "1"),)}))
    inside = Wire("n", 1, ((X, 96), (X, 128)), "straight")
    assert _crossed(env, grid, inside).kind == "straight"


def test_a_wire_along_a_footprint_edge_is_not_a_crossing() -> None:
    env, grid, (box_fp, _) = _env_and_grid()
    edge = Wire("n", 1, ((box_fp.x + box_fp.w, 40), (box_fp.x + box_fp.w, 90)), "straight")
    assert _crossed(env, grid, edge).kind == "straight"


def test_the_route_grid_closes_an_obstacle_and_a_footprint_on_the_far_edge() -> None:
    """R535 R-C: an obstacle (a marker box) and a footprint are closed (layout-0395 R-A)."""
    from fransys_layout.core.occupancy import Occupancy
    from fransys_layout.core.route import _mark_fixed

    env, _, (box_fp, _) = _env_and_grid()
    marker = Box(800, 96, 16, 16)  # x 800..816, y 96..112, edges on the 8 grid
    env = replace(env, obstacles=(Keep("", marker, KeepKind.MARKER, "M"),))
    grid = Occupancy(120, 40, 8)
    _mark_fixed(env, grid)
    assert (102, 12) in grid.hard, "marker far edge column"
    assert (101, 14) in grid.hard, "marker far edge row"
    assert (box_fp.x + box_fp.w) % 8 == 0
    assert ((box_fp.x + box_fp.w) // 8, 13) in grid.hard, "footprint far edge"


def test_a_bundle_lane_through_a_symbol_of_its_fan_stays_as_drawn() -> None:
    """R515 R-A: the symbols of the fan a lane belongs to are its own, though the lane's net has no pin there."""
    from fransys_layout.core.flow_values import Attach, Fan

    env, grid, _ = _env_and_grid()
    fan = Fan("f:m", ("m1", "m2"), (Attach(None, 0, 0, PinRef("B", "1"), net="m1"),), (), None, 2, "below")
    lane = Wire("m1", 1, ((496, 112), (776, 112)), "trunk")
    own = replace(env, fans=frozendict({"f:m": fan}), net_pins=frozendict({"m1": (PinRef("P", "in"),)}))
    assert _crossed(own, grid, lane).kind == "trunk"
    assert not _meets(own, grid, lane, "m1", hard_keeps(own))
    assert _meets(replace(own, fans=frozendict()), grid, lane, "m1", hard_keeps(replace(own, fans=frozendict())))


def test_a_wire_through_a_neighbours_tag_room_stays_as_drawn() -> None:
    """layout-0495: B's footprint holds soft tag room over the wire's column; its body does not."""
    env, grid, (box_fp, _) = _env_and_grid()
    body = Box(box_fp.x + box_fp.w - 8, box_fp.y, 8, box_fp.h)
    placed = {"B": replace(env.placed["B"], body=body)}
    env = replace(env, placed=frozendict(placed), net_pins=frozendict())
    wire = Wire("n", 1, ((624, 80), (624, 132)), "straight")
    drawn = guard(env, grid, Drawn(wires=(wire,)))
    assert drawn.wires == (wire,)
    assert not drawn.findings


def _trunk_of_three(*, wall: bool):
    """A trunk at y 136 from pin A (200) to pin C (400) with pin B (216) tapping inside; a foreign box F stands on it (KI-731)."""
    env = link_env({"A": (200, 100, "N"), "B": (216, 100, "N"), "C": (400, 100, "N")}, {})
    f_box = Box(280, 128, 48, 24)
    placed = {**env.placed, "F": Placed("F", 1, 280, 152, "R0", f_box, f_box, (PinXY("p", 280, 152),))}
    att = [Attach(None, 0, 0, PinRef(s, "p"), net="n") for s in "ABC"]
    fan = Fan("f:n", ("n",), tuple(att[:2]), (att[2],), None, 1, "below")
    env = replace(env, placed=frozendict(placed), fans=frozendict({"f:n": fan}), net_pins=frozendict({"n": tuple(a.pin for a in att)}))
    grid = Occupancy(100, 40, 8)
    for p in placed.values():
        grid.mark_box(p.footprint)
    if wall:
        grid.mark_box(Box(336, 0, 8, 320))
    taps = tuple(Wire("n", 1, ((x, 100), (x, 136)), "drop") for x in (200, 216, 400))
    return env, grid, Drawn(wires=(Wire("n", 1, ((200, 136), (400, 136)), "trunk"), *taps))


def test_a_met_trunk_is_rerouted_as_one_tree_over_all_its_taps() -> None:
    """KI-731: the inner tap is not dropped; the first-to-last reroute left it on nothing."""
    env, grid, drawn = _trunk_of_three(wall=False)
    out = guard(env, grid, drawn)
    drops = [w for w in out.wires if w.kind == "drop"]
    assert [d.points for d in drops] == [((200, 100), (200, 120)), ((216, 100), (216, 120)), ((400, 100), (400, 120))]  # bare feet cut to the tree
    (routed,) = (w for w in out.wires if w.kind == "routed")
    assert routed.points == ((200, 120), (400, 120))  # the tree meets each drop and runs along none (R5136); the inner tap is on it
    pins, ends = {(x, 100) for x in (200, 216, 400)}, [(w, p) for w in out.wires for p in (w.points[0], w.points[-1])]
    held = [p for w, p in ends if p in pins or any(on_segment(p, a, b) for v in out.wires if v is not w for a, b in pairwise(v.points))]
    assert len(held) == len(ends) == 8  # no DANGLING_WIRE_END: every end is on a pin or another wire of the net
    assert out.lost == ()


@pytest.mark.parametrize(("first", "order"), [("trunk", ["trunk", "drop", "drop", "drop"]), ("drop", ["drop", "drop", "drop", "trunk"])])
def test_the_guard_settles_the_kind_it_is_given_first(monkeypatch: pytest.MonkeyPatch, first: str, order: list[str]) -> None:
    """The settle order is a value of the caller: trunks by default (R439), any kind named."""
    env, grid, drawn = _trunk_of_three(wall=False)
    seen: list[str] = []
    real = route_guard._meets
    monkeypatch.setattr(route_guard, "_meets", lambda e, g, w, *a: seen.append(w.kind) or real(e, g, w, *a))
    guard(env, grid, drawn, first)
    assert seen[: len(order)] == order


def test_a_rerouted_tree_stays_on_a_foot_a_rise_is_aimed_at() -> None:
    """A rise routed later ends at its target: the tree and the drop there are not cut back from it."""
    env, grid, drawn = _trunk_of_three(wall=False)
    rise = Rise("n", PinRef("C", "p"), (400, 100), (400, 136), "riser")
    out = guard(env, grid, replace(drawn, rises=(rise,)))
    assert [w.points[-1] for w in out.wires if w.points[-1] == (400, 136)] == [(400, 136)] * 2  # the tree and the drop


def test_a_tree_end_is_cut_where_it_meets_a_held_drop_not_along_it() -> None:
    """The tree end that ran back along a drop stops where it meets the drop; the drop stays whole, so no pin loses its join (R5136)."""
    drop = ((400, 100), (400, 136))
    assert _joined(((200, 112), (400, 112), (400, 136)), [drop]) == ((200, 112), (400, 112))  # not (400, 128): the drop is not shortened


def test_a_met_trunk_with_no_tree_hands_every_tap_to_the_reference_loop() -> None:
    """KI-731: no way for the tree keeps no wire that meets the foreign box; the taps become one Refused."""
    env, grid, drawn = _trunk_of_three(wall=True)
    out = guard(env, grid, drawn)
    assert out.wires == ()
    assert out.lost == (Refused("n", (PinRef("A", "p"), PinRef("B", "p"), PinRef("C", "p"))),)
    own = {"n": (PinRef("A", "p"), PinRef("B", "p")), "m": (PinRef("C", "p"),)}  # KI-947: a pin of another net is no end of this net
    assert guard(replace(env, net_pins=frozendict(own)), grid, drawn).lost == (Refused("n", (PinRef("A", "p"), PinRef("B", "p"))),)
    assert [f.code for f in guard(replace(env, net_pins=frozendict({"n": ()})), grid, drawn).findings] == [
        "WIRE_MEETS_NODE"
    ] * 4  # none of its own left: one warning per stuck wire


def test_a_met_trunk_with_one_tap_and_no_tree_is_handed_to_the_reference_loop_not_kept() -> None:
    """CASE2-CND-B: a one-tap trunk that still meets was kept with no finding; its tap is now one Refused."""
    env, grid, drawn = _trunk_of_three(wall=True)
    drawn = replace(drawn, wires=(drawn.wires[0], drawn.wires[2]))
    out = guard(env, grid, drawn)
    assert out.wires == ()
    assert out.lost == (Refused("n", (PinRef("B", "p"),)),)


def test_a_met_straight_wire_with_no_way_hands_its_pins_to_the_reference_loop() -> None:
    """KI-918: the wire kind is no special case; a stuck straight wire between two pins is kept nowhere and becomes one Refused."""
    env, grid, _ = _trunk_of_three(wall=True)
    straight, foreign = Wire("n", 1, ((200, 100), (400, 100)), "straight"), Wire("m", 1, ((260, 100), (300, 100)), "straight")
    out = guard(env, grid, Drawn(wires=(straight, foreign)))
    assert straight not in out.wires
    assert out.lost == (Refused("n", (PinRef("A", "p"), PinRef("C", "p"))),)


def test_a_stuck_wire_meeting_only_a_handed_wire_is_not_warned() -> None:
    """ROUTE-LOOP-FINAL: the handed wire leaves the page, so the wire that met only it stays as drawn with no WIRE_MEETS_NODE."""
    env, grid, _ = _trunk_of_three(wall=True)
    handed, other = Wire("n", 1, ((200, 100), (400, 100)), "straight"), Wire("m", 1, ((260, 100), (300, 100)), "straight")
    out = guard(env, grid, Drawn(wires=(handed, other)))
    assert out.wires == (other,)
    assert out.lost == (Refused("n", (PinRef("A", "p"), PinRef("C", "p"))),)
    assert out.findings == ()


def test_two_lanes_of_one_fan_that_overlap_are_not_let_through() -> None:
    """KI-919: the guard sees a meeting between two nets of one lane fan; both stood as drawn while the fan's nets were skipped."""
    from fransys_layout.core.flow_values import Attach, Fan

    env, grid, _ = _env_and_grid()
    fan = Fan("f:m1", ("m1", "m2"), (Attach(None, 0, 0, PinRef("B", "1"), net="m1"),), (), None, 2, "below")
    one, two = Wire("m1", 1, ((304, 40), (304, 80)), "drop"), Wire("m2", 1, ((304, 64), (304, 104)), "drop")
    out = guard(replace(env, fans=frozendict({"f:m1": fan})), grid, Drawn(wires=(one, two)))
    assert out.wires != (one, two) or out.findings


def _stuck_drops(xs: tuple[int, ...]) -> Drawn:
    """The three-tap trunk with no foreign box, each drop at `xs` walled in a closed pocket and met by a foreign wire."""
    env, _, drawn = _trunk_of_three(wall=False)
    env, grid = replace(env, placed=frozendict({k: v for k, v in env.placed.items() if k != "F"})), Occupancy(100, 40, 8)
    for box in (
        *(p.footprint for p in env.placed.values()),
        *(b for x in xs for b in (Box(x - 10, 84, 4, 48), Box(x + 6, 84, 4, 48), Box(x - 10, 86, 20, 4))),
    ):
        grid.mark_box(box)
    foreign = tuple(Wire("m", 1, ((x, 112), (x, 128)), "straight") for x in xs)
    return guard(env, grid, replace(drawn, wires=(*drawn.wires, *foreign)))


@pytest.mark.parametrize("xs", [(216,), (200,), (400,), (200, 216), (200, 216, 400)])
def test_a_met_drop_with_no_way_is_handed_with_its_trunk(xs: tuple[int, ...]) -> None:
    """R2195: a stuck tap ends on a trunk, not a pin; one pin handed draws a one-sided stub. The trunk and every tap go as one Refused."""
    out = _stuck_drops(xs)
    assert out.lost == (Refused("n", (PinRef("A", "p"), PinRef("B", "p"), PinRef("C", "p"))),)
    assert [w for w in out.wires if w.net == "n"] == []


def _zero_length_lane(*, riser: bool, taps: int = 2):
    """A drop from T to (80, 52) and M's way up to the same point across a wall: the lane has no trunk wire (KI-1401).

    `taps` 3 adds a second drop, from U above T, to the same point.
    """
    pins = {"T": (80, 28, "N"), "M": (80, 100, "S"), **({"U": (80, 4, "N")} if taps == 3 else {})}
    env = link_env(pins, {})
    wall = Box(0, 60, 320, 20)
    placed = {**env.placed, "wall": Placed("wall", 1, 0, 60, "R0", wall, wall, ())}
    env = replace(env, area=Size(320, 200), placed=frozendict(placed), net_pins=frozendict({"n": tuple(PinRef(k, "p") for k in pins)}))
    drop = Wire("n", 1, ((80, 28), (80, 52)), "drop")
    up = Wire("n", 1, ((80, 100), (80, 52)), "riser")
    rise = Rise("n", PinRef("M", "p"), (80, 100), (80, 52), "riser")
    drops = (drop, Wire("n", 1, ((80, 4), (80, 52)), "drop")) if taps == 3 else (drop,)
    return env, Drawn(wires=(*drops, up) if riser else drops, rises=() if riser else (rise,))


def test_a_blocked_rise_on_a_zero_length_trunk_lane_hands_the_opposite_pin_and_the_next_round_lays_no_drop() -> None:
    env, _ = _zero_length_lane(riser=False)
    drv, leg = Attach(None, 0, 0, PinRef("M", "p"), net="n"), Attach("c", 0, 0, PinRef("T", "p"), net="n")
    fan = Fan("f:n", ("n",), (drv,), (leg,), None, 1, "below")
    env = replace(env, fans=frozendict({"f:n": fan}), trunks=(Trunk("f:n", 1, 52, 80, 80, 1, 0, ((80, 80),), step=8),), bands=((0, 200),))
    _, lost, _ = route_page(env, fixed_page(env))
    assert {p for r in lost for p in r.ends or ()} >= {PinRef("T", "p"), PinRef("M", "p")}, "the rise was not handed with the lane's other pin"
    again = replace(env, lost=frozenset(lost_key(r.net, r.ends or ()) for r in lost))
    page, _, _ = route_page(again, fixed_page(again))
    assert not page.wires, "a wire stays whose end at (80, 52) joins nothing"


def test_a_blocked_riser_on_a_zero_length_trunk_lane_removes_the_opposite_drop() -> None:
    env, drawn = _zero_length_lane(riser=True)
    page, lost, _ = route_page(env, Fixed(drawn))
    assert {p for r in lost for p in r.ends or ()} >= {PinRef("T", "p"), PinRef("M", "p")}, "the riser was not handed with the lane's other pin"
    assert not page.wires, "a wire stays whose end at (80, 52) joins nothing"


def test_a_reroute_that_meets_the_keep_the_first_route_met_is_not_kept() -> None:
    """PIN-EXIT: A* never sees an anchor keep, so `_settle` checks its own output against the hard keeps."""
    env, grid = link_env({}, {}), Occupancy(40, 20, 8)
    env = replace(env, obstacles=(Keep("", Box(96, 0, 16, 160), KeepKind.ANCHOR, "T"),))
    wire = Wire("n", 1, ((16, 40), (200, 40)), "straight")
    drawn = guard(env, grid, Drawn(wires=(wire,)))
    assert drawn.wires == (wire,)
    assert [f.code for f in drawn.findings] == ["WIRE_MEETS_NODE"]


def _stand_env():
    """Pin B.2 on the footprint's south edge with its stand's lead two steps long, and a far pin Q.p below (STAND-TAP)."""
    fp, q_fp = Box(40, 0, 48, 72), Box(56, 160, 16, 16)
    placed = {
        "B": Placed("B", 1, 40, 0, "R0", Box(48, 0, 32, 40), fp, (PinXY("2", 64, 40),)),
        "Q": Placed("Q", 1, 56, 160, "R0", q_fp, q_fp, (PinXY("p", 64, 160),)),
    }
    sides = {("B", "2", "R0"): "S", ("Q", "p", "R0"): "N"}
    keep, lead = Keep("", Box(56, 56, 16, 16), KeepKind.ANCHOR, "B", "n", (64, 56)), Wire("B", 1, ((64, 40), (64, 56)), "straight")
    env = replace(
        link_env({}, {}),
        placed=frozendict(placed),
        sides=frozendict(sides),
        obstacles=(keep,),
        anchor_leads=(lead,),
        net_pins=frozendict({"n": (PinRef("B", "2"), PinRef("Q", "p"))}),
    )
    grid = Occupancy(100, 40, 8)
    for p in placed.values():
        grid.mark_box(p.footprint)
    return env, grid


@pytest.mark.rule("JOINTS")
def test_a_fixed_straight_wire_of_a_tapped_pin_laid_through_its_stand_comes_back_routed_and_turns_at_the_tap() -> None:
    """STAND-TAP: the pin's own stand never seals it; the wire leaves its lead at the first grid point, along the tap row."""
    env, grid = _stand_env()
    drawn = guard(env, grid, Drawn(wires=(Wire("n", 1, ((64, 40), (64, 160)), "straight"),)))
    (wire,) = drawn.wires
    assert wire.kind == "routed"
    assert wire.points[:3] == ((64, 40), (64, 48), (32, 48))
    assert drawn.lost == ()
    assert not drawn.findings


def test_a_lost_rise_on_a_zero_length_lane_of_three_taps_hands_every_pin_never_its_own_alone(monkeypatch) -> None:
    """KI-1000: hand_rise is reached, and what it hands holds the rise's pin and both opposite pins (no `(rise.pin,)` fallback)."""
    from fransys_layout.core import route as route_mod

    env, drawn = _zero_length_lane(riser=False, taps=3)
    handed: list[Refused] = []
    real = route_mod.hand_rise
    monkeypatch.setattr(route_mod, "hand_rise", lambda *a: handed.append(real(*a)) or handed[-1])
    route_page(env, Fixed(drawn))
    assert handed, "no rise was handed: the witness does not reach hand_rise"
    assert all(set(r.ends or ()) == {PinRef(k, "p") for k in "TMU"} for r in handed)


def test_a_rerouted_drop_that_joins_its_trunk_ends_where_it_first_meets_it() -> None:
    """ANNEX-ONE-LOOP: a drop sent round a foreign wire's end stops at its own trunk, and runs on along it to its old end as no wire."""
    env, grid, _ = _env_and_grid()
    trunk = Wire("n", 1, ((400, 80), (600, 80)), "trunk")
    foreign = Wire("o", 1, ((416, 72), (432, 72)), "straight")  # its end stands on the drop's way
    drop = Wire("n", 1, ((432, 56), (432, 80)), "drop")
    got = guard(env, grid, Drawn(wires=(trunk, foreign, drop))).wires[2]
    assert got.kind == "routed"
    assert got.points[0] == (432, 56)
    assert got.points[-1] != (432, 80)
    assert got.points[-1][1] == 80
    assert all(p[1] != 80 for p in got.points[:-1])


def test_a_rerouted_drop_is_refused_where_its_trunk_ends_at_its_old_foot() -> None:
    """R7549: the foot moved along such a trunk would leave the trunk's end as a stub."""
    env, grid, _ = _env_and_grid()
    trunk, drop = Wire("n", 1, ((400, 80), (432, 80)), "trunk"), Wire("n", 1, ((432, 56), (432, 80)), "drop")
    walls = Wire("o", 1, ((416, 72), (432, 72)), "straight"), Wire("p", 1, ((440, 64), (440, 96)), "straight")
    assert guard(env, grid, Drawn(wires=(trunk, *walls, drop))).wires[3] == drop


@pytest.mark.parametrize(("net", "moved"), [("m", True), ("n", False)])
def test_a_fixed_wire_leaves_the_port_of_another_nets_power_symbol(net, moved) -> None:
    outline = Box(536, 112, 16, 16)  # the port lies on its edge, so the run is in no box
    anchor = Keep("", outline, KeepKind.ANCHOR, "T", net, (544, 112))
    env = replace(link_env({}, {}), obstacles=(anchor,))
    grid = Occupancy(100, 40, 8)
    grid.mark_box(outline)
    run = Wire("n", 1, ((496, 112), (600, 112)), "straight")
    wire = _crossed(env, grid, run)
    assert ((wire.kind, (544, 112) in wire.points) == ("routed", False)) if moved else (wire == run)
