"""Stage 1: lanes of one column are offset through every symbol they share (layout-0370, R347)."""

from __future__ import annotations

import itertools
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from turn_fixtures import refit

from fransys_layout.core.pack_sep import separation
from fransys_layout.core.topology_lanes import _clear
from fransys_layout.core.values import Box

from .flow_builders import OPTIONS, elem, flow_of, free, hub_pins, net, poles
from .pack_fixtures import placed

if TYPE_CHECKING:
    from fransys_layout.core.flow_values import FlowGraph


def offsets(flow: FlowGraph, *syms: str) -> list[int]:
    """The offsets of the lanes that hold one of `syms`, in lane order."""
    return [lane.offset for column in flow.columns for lane in column.lanes if any(c.sym in syms for c in lane.cells)]


def two_shared_symbols() -> FlowGraph:
    """Poles a and b; lane a0-u0 holds only a, lanes b0-b2 only b, a bridge holds both at pole 3."""
    syms = [
        poles("a", 4),
        poles("b", 4),
        *(elem(n) for n in ("u0", "m", "t0", "t1", "t2")),
    ]
    nets = [
        net("na", "a.s0", "u0.n"),
        net("nb", "a.s3", "m.n"),
        net("nc", "m.s", "b.n3"),
        *(net(f"nt{k}", f"b.s{k}", f"t{k}.n") for k in range(3)),
    ]
    return flow_of(syms, nets)


def test_lanes_that_share_only_the_second_symbol_keep_their_pole_spacing() -> None:
    """The first-binder rule gave the three b lanes one offset; their feet stood on each other."""
    feet = offsets(two_shared_symbols(), "t0", "t1", "t2")
    assert [o - feet[0] for o in feet] == [0, 24, 48]


def test_a_second_path_that_disagrees_keeps_the_first_path_and_says_nothing() -> None:
    syms = [poles("a", 3), poles("b", 3), elem("m1"), elem("m2")]
    nets = [
        net("n1", "a.s0", "m1.n"),
        net("n2", "m1.s", "b.n0"),
        net("n3", "a.s1", "m2.n"),
        net("n4", "m2.s", "b.n2"),
    ]
    flow = flow_of(syms, nets)
    assert not flow.findings
    assert offsets(flow, "m1", "m2") == [0, 24]


@pytest.mark.rule("KEEP-OUT")
def test_lanes_whose_own_cells_would_overlap_stand_a_footprint_apart() -> None:
    """Two 40 wide bodies under poles 24 apart overlapped; the shared box may, the bodies may not."""
    syms = [poles("a", 2), elem("t0", 40), elem("t1", 40), elem("u0"), elem("u1")]
    nets = [
        net("n0", "u0.s", "a.n0"),
        net("n1", "u1.s", "a.n1"),
        net("m0", "a.s0", "t0.n"),
        net("m1", "a.s1", "t1.n"),
    ]
    o0, o1 = offsets(flow_of(syms, nets), "t0"), offsets(flow_of(syms, nets), "t1")
    assert abs(o1[0] - o0[0]) >= 40


@pytest.mark.rule("KEEP-OUT")
def test_lanes_the_pole_boxes_leave_at_one_offset_stand_a_hub_apart() -> None:
    """R1208: pole box a puts lane 1 where q puts lane 2; every lane head takes a hub, so no two stand under one another."""
    syms = [poles("a", 2), poles("q", 4), elem("t2"), elem("t3"), *(free(f"h{k}") for k in range(4))]
    heads = ("a.n0", "a.n1", "t2.n", "t3.n")
    nets = [
        net("n0", "a.s0", "q.n0"),
        net("n1", "a.s1", "q.n2"),
        net("n2", "t2.s", "q.n1"),
        net("n3", "t3.s", "q.n3"),
        *(net(f"f{k}", *hub_pins(f"h{k}"), head) for k, head in enumerate(heads)),
    ]
    at = sorted(o for k in range(4) for o in offsets(flow_of(syms, nets), f"h{k}"))
    assert min(b - a for a, b in itertools.pairwise(at)) >= 16


@pytest.mark.rule("KEEP-OUT")
def test_no_lanes_wire_stands_on_the_body_of_another_lane() -> None:
    """R1210: a narrow lane beside a wide body, poles 24 apart: the wide body's edge stood on the narrow lane's wire."""
    syms = [poles("a", 2), elem("t0", 0), elem("t1", 48), elem("u0"), elem("u1")]
    nets = [net("n0", "u0.s", "a.n0"), net("n1", "u1.s", "a.n1"), net("m0", "a.s0", "t0.n"), net("m1", "a.s1", "t1.n")]
    flow = flow_of(syms, nets)
    (o0,), (o1,) = offsets(flow, "t0"), offsets(flow, "t1")
    assert abs(o0 - o1) > 24


@pytest.mark.rule("LANE-CLEAR")
def test_two_interleaved_pole_blocks_beside_one_hub_move_as_one_and_stand_a_gap_apart() -> None:
    """R1482: a and b are 3-pole blocks on the even and the odd poles of hub h; each keeps its pole pitch, and b clears a's body."""
    hub = replace(poles("h", 6), nodes=tuple((f"n{k}", f"s{k}") for k in range(6)))  # a pole box: each pole joins its two pins
    syms = [hub, poles("a", 3), poles("b", 3), *(elem(f"{c}{k}") for c in "sl" for k in range(6))]
    nets = [
        *(net(f"h{k}", f"h.s{k}", f"l{k}.n") for k in range(6)),
        *(net(f"a{k}", f"a.s{k}", f"h.n{2 * k}") for k in range(3)),
        *(net(f"b{k}", f"b.s{k}", f"h.n{2 * k + 1}") for k in range(3)),
        *(net(f"sa{k}", f"s{2 * k}.s", f"a.n{k}") for k in range(3)),
        *(net(f"sb{k}", f"s{2 * k + 1}.s", f"b.n{k}") for k in range(3)),
    ]
    flow = flow_of(syms, nets)
    a, b = offsets(flow, "a"), offsets(flow, "b")
    assert [y - x for x, y in itertools.pairwise(a)] == [48, 48]
    assert [y - x for x, y in itertools.pairwise(b)] == [48, 48]
    assert abs(b[0] - a[0]) >= 72 + OPTIONS.column_gap_min


@pytest.mark.rule("KEEP-OUT")
@pytest.mark.parametrize(("ink", "width"), [(None, 40), (Box(-8, -16, 16, 32), 16)])
def test_lanes_beside_a_shared_symbol_stand_a_text_free_keepout_and_a_gap_apart(ink: Box | None, width: int) -> None:
    """KI-571, R5559: two bodies with 40 wide keep-outs, poles 24 apart; the lanes stand the ink (else the keep-out) and a gap apart."""
    wide = {"keepout": Box(-20, -16, 40, 32), "footprint": Box(-20, -16, 40, 32), "ink": ink}
    syms = [poles("a", 2), refit(elem("t0"), **wide), refit(elem("t1"), **wide), elem("u0"), elem("u1")]
    nets = [net("n0", "u0.s", "a.n0"), net("n1", "u1.s", "a.n1"), net("m0", "a.s0", "t0.n"), net("m1", "a.s1", "t1.n")]
    (o0,), (o1,) = offsets(flow_of(syms, nets), "t0"), offsets(flow_of(syms, nets), "t1")
    assert abs(o1 - o0) == max(width + OPTIONS.column_gap_min, 24)


@pytest.mark.rule("STRAIGHT")
@pytest.mark.rule("LANE-CLEAR")
@pytest.mark.parametrize(("at", "pushed"), [pytest.param(16, 16, marks=pytest.mark.rule("LANE-CLEAR"), id="LANE-CLEAR"), (12, 24)])
def test_a_hub_is_pushed_only_where_its_keepout_overlaps_the_one_before(at: int, pushed: int) -> None:
    """R5559: hubs 16 wide on poles 16 apart only touch and stay; at 12 apart they overlap and move a gap (8) from the one before."""
    assert _clear(((), ()), [0, at], {}, [0, 1], ([(-8, 8), (-8, 8)], 8, 4)) == [0, pushed]


@pytest.mark.rule("LANE-CLEAR")
@pytest.mark.parametrize(("width", "apart"), [(32, 24), (48, 32)])
def test_a_lane_that_is_only_a_wire_stands_clear_of_the_body_beside_it(width: int, apart: int) -> None:
    """WIRE-ALONG-COIL: two shared pole pairs, a body in one lane and nothing but the wire in the other.

    A body 16 wide of its axis keeps the pole pitch of 24; one 24 wide would have the wire on its edge and is given a grid more.
    """
    box = Box(-(width // 2), -16, width, 32)
    syms = [poles("a", 2), poles("b", 2), refit(elem("c"), keepout=box, footprint=box)]
    nets = [net("n0", "a.s0", "c.n"), net("n1", "c.s", "b.n0"), net("n2", "a.s1", "b.n1")]
    assert offsets(flow_of(syms, nets), "a") == [0, apart]


def _keepouts_and_the_gap_apart() -> None:
    """Keep-outs 48 and 16 wide: half of each and the gap, 40; the widest twice would be 56."""
    near, far = elem("t0", 48), elem("t1", 16)
    apart = 24 + 8 + OPTIONS.column_gap_min
    assert separation(placed("a", "t0"), placed("b", "t1"), {"t0": near, "t1": far}, OPTIONS) == apart
    syms = [poles("a", 2), near, far, elem("u0"), elem("u1")]
    nets = [net("n0", "u0.s", "a.n0"), net("n1", "u1.s", "a.n1"), net("m0", "a.s0", "t0.n"), net("m1", "a.s1", "t1.n")]
    (o0,), (o1,) = offsets(flow_of(syms, nets), "t0"), offsets(flow_of(syms, nets), "t1")
    assert abs(o1 - o0) == apart


@pytest.mark.rule("STRAIGHT")
@pytest.mark.parametrize("case", [pytest.param(_keepouts_and_the_gap_apart, marks=pytest.mark.rule("KEEP-OUT"), id="KEEP-OUT")])
def test_two_neighbours_stand_apart_on_columns_and_on_lanes(case) -> None:
    case()
