"""Stage 8a: where each end of a planned reference stands, and what the marker names."""

from __future__ import annotations

import itertools
from collections import Counter
from dataclasses import replace
from types import SimpleNamespace
from typing import TYPE_CHECKING

import pytest
from options_fixtures import core_options
from turn_fixtures import marker_views, plain_boxes, turn_pin

from fransys_layout.core import AnnexBox, Facts, PinRef, PlacementProblem, Size, Unit
from fransys_layout.core.anchors import wire_keeps
from fransys_layout.core.clearance import Keep, KeepKind, room
from fransys_layout.core.errors import CoreError
from fransys_layout.core.fallback import fallback
from fransys_layout.core.flow_values import Attach, Fan, Reach
from fransys_layout.core.geometry import inside, marker_box, marker_box_at, overlaps
from fransys_layout.core.hangings import hung_keeps
from fransys_layout.core.leg_lines import leg_feet, leg_lines
from fransys_layout.core.outline import outline_keeps
from fransys_layout.core.outputs import Anchored, Demand, Marker, Outline, Refused, Trunk, Wire
from fransys_layout.core.place import place_pages
from fransys_layout.core.route_env import Drawn
from fransys_layout.core.route_fixed import Fixed
from fransys_layout.core.solve_steps import sided
from fransys_layout.core.text_ends import (
    MarkEnv,
    Stand,
    _lane_stand,
    bundle_nets,
    end_stand,
    leg_stand,
    legless_pins,
    mark_env,
    pin_stand,
)
from fransys_layout.core.text_markers import (
    Standing,
    _all_keeps,
    _lanes,
    _lead_hit,
    _missed,
    _moved,
    _open,
    _order,
    _room,
    _slot,
    _stride,
    placed_marks,
    stagger,
    stand_ref,
)
from fransys_layout.core.values import Box, Bundle, CutEnd, Finding, MarkerBoxes, OutlineRoom, Pin, Ref, RefEnd, RefKind, StandClass, g_text

from . import pipeline_fixtures
from .conftest import MARKERS
from .cut_fixtures import box_sym, net
from .flow_builders import conductors
from .text_fixtures import KIND_OF, PLANTS, marker_counts, plan_counts, star_two_tied

AREA = Size(1312, 854)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from fransys_layout.core import Orientation, Placements, Side
    from fransys_layout.core.flow_values import CutResult

OPTIONS = core_options(
    marker_boxes=MARKERS,
    marker_vertical=frozenset({"R90", "R270", "MR90", "MR270"}),
)  # el's facing views: the rows keep the flags' room, so no end stands past the page (R436)
PIN = PinRef("S", "p")
STUB = Ref("n", RefKind.STUB, (RefEnd(1, None, PIN),), 0)


def _env(side: Side, orient: Orientation, trunks: tuple[Trunk, ...] = ()) -> MarkEnv:
    by_fan: dict[tuple[int, str], tuple[Trunk, ...]] = {}
    for t in trunks:
        by_fan[(t.page, t.fan)] = (*by_fan.get((t.page, t.fan), ()), t)
    return MarkEnv(
        OPTIONS,
        Size(1312, 854),
        {("S", "p"): (1, 100, 200, orient)},
        {("S", "p", orient): turn_pin(Pin("p", side, 0, 0, 0), orient).side},
        by_fan,
        {},
        ranks={"S": 0, "H": 1},
        columns={"c": (0,), "c1": (0,), "c2": (0,)},
    )


# the pin's own side, the orientation: the side the marker stands on
TURNS = [  # the symbol's tip, its origin, sits at the pin whichever way the marker turns
    ("E", "R0", (100, 200), "R0"),
    ("W", "R0", (100, 200), "R180"),
    ("N", "R0", (100, 200), "R270"),
    ("S", "R0", (100, 200), "R90"),
    ("E", "R180", (100, 200), "R180"),
    ("W", "R180", (100, 200), "R0"),
    ("N", "R180", (100, 200), "R90"),
    ("S", "R180", (100, 200), "R270"),
    ("E", "MR0", (100, 200), "R180"),
    ("E", "MR180", (100, 200), "R0"),
]


@pytest.mark.parametrize(("side", "orient", "xy", "turn"), TURNS)
def test_a_pin_marker_stands_its_origin_so_the_box_touches_the_pin(side, orient, xy, turn) -> None:
    stand = pin_stand(_env(side, orient), PIN, 1, STUB)
    assert (stand.x, stand.y) == xy
    assert (stand.end, stand.orient) == (PIN, turn)


@pytest.mark.parametrize(("side", "xy"), [("E", (96, 200)), ("W", (104, 200)), ("S", (100, 196)), ("N", (100, 204))])
def test_the_near_edge_of_the_marker_option_sits_at_the_pin(side, xy) -> None:
    """A box that starts 4 inside its origin: the origin backs off, the near edge meets the pin."""
    env = _env(side, "R0")
    got = pin_stand(
        replace(
            env,
            options=core_options(
                marker_boxes=plain_boxes(marker_views(Box(4, -8, 44, 16))),
            ),
        ),
        PIN,
        1,
        STUB,
    )
    assert (got.x, got.y) == xy


@pytest.mark.parametrize(("side", "orient", "turn"), [("E", "R90", "R90"), ("E", "MR180", "R0")])
def test_a_quarter_turn_and_a_mirror_have_a_side_map(side, orient, turn) -> None:
    """Every orientation turns the pin side (layout-0306): E at R90 faces S, E at MR180 faces E."""
    assert pin_stand(_env(side, orient), PIN, 1, STUB).orient == turn


def test_a_pin_that_is_not_placed_raises_naming_the_net_and_kind() -> None:
    with pytest.raises(CoreError, match=r"net n \(stub\) has no placed pin S.q"):
        pin_stand(_env("E", "R0"), PinRef("S", "q"), 1, STUB)


def test_a_pin_on_another_page_raises_naming_the_net_and_page() -> None:
    with pytest.raises(CoreError, match=r"net n \(stub\) names S.p, which is placed on another page"):
        pin_stand(_env("E", "R0"), PIN, 2, STUB)


def _fan_env() -> MarkEnv:
    """Fan f has a trunk in row 0 (x 40 to 500, y 100) and one in row 1 (x 60 to 400, y 300)."""
    trunks = (
        Trunk("f", 1, 100, 40, 500, 1, 0, ((40, 500),), step=8),
        Trunk("f", 1, 300, 60, 400, 1, 1, ((60, 400),), step=8),
    )
    env = _env("E", "R0", trunks)
    fan = Fan("f", ("fa", "fb"), (), (), "H", 1, "S")
    return replace(env, fans={"f": fan})


def test_an_arrow_stands_at_the_right_end_of_the_first_row_and_the_left_end_of_the_next() -> None:
    ref = Ref("f", RefKind.ARROW, (RefEnd(1, "c1", PIN, 0), RefEnd(1, "c2", PIN, 1)), 0)
    env = _fan_env()
    first, second = (end_stand(env, ref, e, i) for i, e in enumerate(ref.ends))
    assert (first.orient, second.orient) == ("R0", "R180")  # east of x1, west of x0
    one = marker_box_at(first.x, first.y, OPTIONS, first.orient, (None, "tag"))
    two = marker_box_at(second.x, second.y, OPTIONS, second.orient, (None, "tag"))
    assert (one.x, one.y + one.h // 2, first.end) == (500, 100, PIN)  # near edge at x1
    assert (two.x + two.w, two.y + two.h // 2, second.end) == (60, 300, PIN)  # near edge at x0


@pytest.mark.parametrize(
    ("end", "message"),
    [
        (RefEnd(1, "c3", PIN, 2), r"net f \(arrow\): no trunk in row 2"),
        (RefEnd(2, "c1", PIN, 0), r"net f \(arrow\): fan f has no trunk"),
    ],
)
def test_an_arrow_end_with_no_trunk_raises_naming_the_net_and_page(end: RefEnd, message: str) -> None:
    ref = Ref("f", RefKind.ARROW, (end,), 0)
    with pytest.raises(CoreError, match=message):
        end_stand(_fan_env(), ref, ref.ends[0], 0)


def test_a_one_sided_stub_of_a_net_in_no_fan_raises_naming_the_net() -> None:
    ref = Ref("zz", RefKind.ARROW, (RefEnd(1, "c1", PIN, 0),), 0)
    with pytest.raises(CoreError, match="net zz is in no fan"):
        leg_stand(_fan_env(), ref, ref.ends[0], 0)


def test_a_stub_follows_the_pin_rule_like_a_tag() -> None:
    ref = Ref("fb", RefKind.STUB, (RefEnd(1, "c1", PIN),), 0)
    stand = end_stand(_fan_env(), ref, ref.ends[0], 0)
    want = pin_stand(_fan_env(), PIN, 1, ref)
    assert (stand.x, stand.y, stand.end, stand.orient) == (want.x, want.y, PIN, want.orient)
    assert marker_box_at(stand.x, stand.y, OPTIONS, stand.orient, (None, "tag")).x == 100  # near edge at the pin


# the planted problems, through the stages


@pytest.fixture(scope="module")
def built() -> dict[str, tuple[CutResult, Placements, tuple[Marker, ...]]]:
    out = {}
    for name, plant in PLANTS.items():
        prob = plant()
        cut = pipeline_fixtures.cut_of(prob, OPTIONS)
        pl = place_pages(cut, prob, OPTIONS)
        out[name] = (cut, pl, placed_marks(cut, pl, prob, OPTIONS, {})[0])
    return out


@pytest.fixture(scope="module")
def missed(built) -> dict[str, tuple[Finding, ...]]:
    """REFERENCE_UNPLACED of each plant: these options keep no marker room, so a top end overhangs."""
    return {name: placed_marks(cut, pl, PLANTS[name](), OPTIONS, {})[1] for name, (cut, pl, _) in built.items()}


@pytest.mark.parametrize("name", PLANTS)
def test_no_plant_marker_asks_room_because_of_its_own_planned_hanging(built, name: str) -> None:
    """R4237: a marker's own planned hanging is not reader text; the plants' stands ask no room (main: 0)."""
    cut, pl, _ = built[name]
    assert not placed_marks(cut, pl, PLANTS[name](), OPTIONS, {})[2]


@pytest.mark.parametrize("name", PLANTS)
def test_each_plant_gets_one_marker_for_each_planned_end_of_each_kind(built, missed, name: str) -> None:
    """Each planned end is a marker inside the page, or a REFERENCE_UNPLACED finding (R436)."""
    cut, _, markers = built[name]
    assert plan_counts(cut)[KIND_OF[name]] > 0
    unplaced = Counter(RefKind(f.text.split()[0]) for f in missed[name])
    assert marker_counts(markers) + unplaced == plan_counts(cut)


@pytest.mark.parametrize("name", PLANTS)
def test_markers_come_in_the_plans_order_and_stand_on_their_ends_pages(built, name: str) -> None:
    """Each end's marker, placed or not (REFERENCE_UNPLACED drops it, R436), in the plan's order."""
    cut, pl, placed = built[name]
    prob = PLANTS[name]()
    env = mark_env(cut, pl, prob, OPTIONS)
    pairs = [p for ref in cut.spec.reference_plan for p in stand_ref(env, ref)]
    own = {r.net: bundle_nets(env, r.net) for r in cut.spec.reference_plan}
    assert [m for m in _stag(pairs, OPTIONS, AREA, _all_keeps(env, pl, prob, OPTIONS, {}), own) if isinstance(m, Marker)] == list(placed)
    markers = [m for m, _ in pairs]
    want = [(r.net, r.kind, sorted(e.page for e in r.ends)) for r in cut.spec.reference_plan]
    got, i = [], 0
    for _, _, pages in want:
        got.append([m.page for m in markers[i : i + len(pages)]])
        i += len(pages)
    assert got == [p for _, _, p in want]
    assert [(m.net, m.kind) for m in markers] == [(n, k) for n, k, pages in want for _ in pages]


def test_one_stub_per_pin_stands_at_each_pin_that_reaches_an_outside_pin(built, missed) -> None:
    """CUT-CONTINUATION D1: x.e and z.e both reach the outside pin out.x, and each stands its own stub naming it (no bundle of legs)."""
    _, _, markers = built["unit_boundary_stubs"]
    stubs = [m for m in markers if m.kind == "stub"]
    assert [(m.end, m.also, m.far) for m in stubs] == [(PinRef(s, "e"), (), (PinRef("out", "x"),)) for s in ("x", "z")]
    assert missed["unit_boundary_stubs"] == ()  # no pin of the net is left without a stub: no CONNECTION_NOT_DRAWN


def test_a_row_wrapped_fan_has_arrows_in_different_rows_of_one_page(built) -> None:
    cut, _, markers = built["row_wrapped_fan"]
    first, second = markers[0], markers[1]
    assert first.page == second.page
    assert first.y != second.y
    assert first.x > second.x  # the right end of the first row, the left end of the next
    assert len(cut.spec.pages[0].rows) > 1


def test_a_tag_stands_at_a_pin_of_its_net(built) -> None:
    _, _, markers = built["tag_chain"]
    assert [m.end for m in markers] == [PinRef("k01", "s"), PinRef("k02", "n")]


@pytest.mark.parametrize("kind", [RefKind.ARROW, RefKind.STUB, RefKind.TAG])
def test_an_arrow_stub_or_tag_end_with_no_pin_raises_naming_the_net_and_page(kind) -> None:
    net = "fb" if kind is RefKind.STUB else "f"
    ref = Ref(net, kind, (RefEnd(1, "c1", None, 0),), 0)
    with pytest.raises(CoreError, match=rf"net {net} \({kind.value}\): the end names no pin"):
        _order(_fan_env(), ref, ref.ends[0])


def test_every_marker_of_the_plants_names_a_pin(built) -> None:
    assert all(m.end is not None for _, _, markers in built.values() for m in markers)


def test_an_arrow_end_with_no_row_is_refused_by_stand_ref_with_the_fix() -> None:
    ref = Ref("f", RefKind.ARROW, (RefEnd(1, "c1", PIN, None),), 0)
    with pytest.raises(
        CoreError,
        match=r"net f \(arrow\): the end names no row; stage 4 fills RefEnd.row and pin",
    ):
        stand_ref(_fan_env(), ref)


def test_a_stub_end_with_no_pin_is_refused_by_stand_ref_with_the_fix() -> None:
    ref = Ref("n", RefKind.STUB, (RefEnd(1, None, None),), 0)
    with pytest.raises(CoreError, match=r"names no pin; stage 4 fills RefEnd.row and pin"):
        stand_ref(_env("E", "R0"), ref)


def test_a_stub_end_with_no_row_but_a_pin_is_not_refused() -> None:
    markers = stand_ref(_env("E", "R0"), STUB)
    assert len(markers) == 1


# the stagger (I8.7) and the cyclic far end (I8.4)


def _stag(*args) -> list[Marker | Demand]:
    """The marker each slot stands, else the room Demand it asks."""
    return [got for k in stagger(*args) if (got := k.marker or k.ask)]


def _all(markers: Sequence[Marker | Demand]) -> list[Marker]:
    """The markers, each placed (none dropped for want of room)."""
    assert all(isinstance(m, Marker) for m in markers)
    return [m for m in markers if isinstance(m, Marker)]


def _box_of(m: Marker | Demand | None):
    assert isinstance(m, Marker)
    return marker_box(m, OPTIONS)


def test_two_spilled_pins_16_g_apart_stand_each_at_its_lead_end_and_do_not_overlap(built) -> None:
    """R1407: a cut pin's lead is a keep from the pin to its step-out, so a marker at that end is fed and stays level (R879)."""
    _, _, markers = built["spilled_pair"]
    pair = [m for m in markers if m.end.sym == "A1"]
    assert [m.end.pin for m in pair] == ["p18", "p19"]
    first, second = pair
    assert first.x + 16 == second.x
    assert second.y == first.y
    assert not overlaps(_box_of(first), _box_of(second))


@pytest.mark.parametrize("name", PLANTS)
def test_no_two_markers_of_a_page_overlap(built, name: str) -> None:
    markers = built[name][2]
    for i, a in enumerate(markers):
        for b in markers[i + 1 :]:
            assert a.page != b.page or not overlaps(_box_of(a), _box_of(b))


def test_the_spilled_pair_overlaps_without_the_levels() -> None:
    pairs = stand_ref(_pair_env(), _pair_ref())
    plain = [m for m, _ in pairs]
    assert overlaps(_box_of(plain[0]), _box_of(plain[1]))
    staggered = _all(_stag(pairs, OPTIONS, AREA, {}, {}))
    assert not overlaps(_box_of(staggered[0]), _box_of(staggered[1]))


@pytest.mark.parametrize("kind", [RefKind.TAG, RefKind.STUB])
def test_a_marker_with_no_slot_gives_the_room_demand_of_its_owner_and_its_finding_says_so(kind: RefKind) -> None:
    """Layout-0559 (R436): a box off the page is no slot; the marker gives the room above its owner, never None. KI-912: its finding names
    the conductor, the unmet demand and what the drop costs."""
    ref = replace(_pair_ref(), kind=kind)
    pairs = stand_ref(_pair_env(), ref)
    lifted = _stag(pairs, OPTIONS, AREA, {}, {})[1]
    assert isinstance(lifted, Marker)
    dy = _box_of(lifted).y + 1
    up = [(replace(m, y=m.y - dy, far=(PinRef("T", "1"),)), replace(st, y=st.y - dy)) for m, st in pairs]
    got = stagger(up, OPTIONS, AREA, {}, {})
    ask = got[1].ask
    assert isinstance(got[0].marker, Marker)
    assert got[1].marker is None
    assert isinstance(ask, Demand)
    assert (ask.gap, ask.owner, ask.side) == ("", "S", pairs[0][1].side)
    assert ask.room > OPTIONS.label_gap
    (found,) = _missed(ref, up, got)
    assert found.code == "REFERENCE_UNPLACED"
    assert "of net n for the conductor to T/1" in found.text
    assert found.text.endswith(f"room demand of {g_text(ask.room)} G on side {ask.side} of S stays unmet")
    assert "dropped" not in found.text


def test_a_marker_lifted_past_its_rows_band_stands_at_its_first_slot_and_asks_room() -> None:
    """R1333, R2411: the row band is a hard limit of the fit test; the pair's second level, one G over the band top, has no slot: it stands
    at its first, its drawn box inside the page, and the room goes to widen."""
    pairs = stand_ref(_pair_env(), _pair_ref())
    lifted = _stag(pairs, OPTIONS, AREA, {}, {})[1]
    assert isinstance(lifted, Marker)
    top = _box_of(lifted).y + 1
    banded = [(m, replace(st, band=(top, m.y))) for m, st in pairs]
    got = stagger(banded, OPTIONS, AREA, {}, {})
    assert isinstance(got[0].marker, Marker)
    assert isinstance(got[1].marker, Marker)
    assert isinstance(got[1].ask, Demand)


def test_an_n_side_stand_whose_first_slot_is_met_by_a_riser_asks_no_room() -> None:
    """R6654: wires stacked to the page edge leave no slot; room given behind the riser only lengthens it, so the first slot stands, no ask."""
    marker = Marker("n", RefKind.STUB, 1, 100, 200, PIN, "R270", ref=0)
    riser = Keep("", Box(100, 160, 0, 40), KeepKind.WIRE, "f", "f")  # met by the first slot only
    stacked = [Keep("", Box(40, y, 120, 0), KeepKind.WIRE, "f", "f") for y in range(56, 200, 8)]  # the slot off the page is clear
    ((got, ask, *_),) = stagger([(marker, Stand(100, 200, PIN, "R270", "N"))], OPTIONS, AREA, {1: [riser, *stacked]}, {})
    assert isinstance(got, Marker)
    assert (got.x, got.y, ask) == (100, 200, None)


def _pair_env() -> MarkEnv:
    pins = {("S", "p"): (1, 100, 200, "R0"), ("S", "q"): (1, 108, 200, "R0")}
    sides = {("S", "p", "R0"): "N", ("S", "q", "R0"): "N"}
    return replace(_env("N", "R0"), pins=pins, sides=sides)


def _pair_ref() -> Ref:
    return Ref("n", RefKind.TAG, (RefEnd(1, "c", PinRef("S", "p")), RefEnd(1, "c", PinRef("S", "q"))), 0)


def _fed_by(pairs: Sequence[tuple[Marker, Stand]]) -> dict[int, list[Keep]]:
    """One fixed wire for each marker, arriving at it from behind (R879): the marker never moves."""
    wires = []
    for m, st in pairs:
        far = m.x + (40 if st.side == "W" else -40)
        wires.append(Keep("", Box(min(m.x, far), m.y, 40, 0), KeepKind.WIRE, "f", None, None, ((m.x, m.y), (far, m.y))))
    return {pairs[0][0].page: wires}


def test_an_arrow_and_a_stub_of_two_sides_that_meet_stay_at_their_anchors() -> None:
    arrow = Marker("f", RefKind.ARROW, 1, 120, 500, PIN, "R180", ref=0)  # box west of x 120
    stub = Marker("f", RefKind.STUB, 1, 96, 500, PIN, ref=0)  # box east of x 96
    pairs = [(arrow, Stand(120, 500, PIN, "R180", "W")), (stub, Stand(96, 500, PIN, "R0", "E"))]
    assert overlaps(_box_of(arrow), _box_of(stub))
    got = _all(_stag(pairs, OPTIONS, AREA, _fed_by(pairs), {}))
    assert got == [arrow, stub]  # the overlap is counted, a step would leave the wire (R453)


def test_two_markers_of_different_nets_on_different_sides_of_one_corner_cell_do_not_overlap() -> None:
    """KI-1006 (R4030): a placed marker's box is a keep for the markers after it, so text never prints over text (R2647)."""
    up = Marker("a", RefKind.TAG, 1, 100, 200, PIN, "R270", lines=1, ref=0)  # box above its pin
    beside = Marker("b", RefKind.STUB, 1, 96, 160, PinRef("S", "q"), "R0", ref=0)  # box east of its pin, across the tag's box
    pairs = [(up, Stand(100, 200, PIN, "R270", "N")), (beside, Stand(96, 160, beside.end, "R0", "E"))]
    assert overlaps(_box_of(up), _box_of(beside))
    got = _stag(pairs, OPTIONS, AREA, {}, {})
    assert all(isinstance(k, Marker) for k in got)
    assert not overlaps(_box_of(got[0]), _box_of(got[1]))


def test_a_crowded_wall_leaves_every_marker_at_its_anchor_inside_the_page() -> None:
    """Six west boxes and a late east box overlap: none steps off its wire end (R453)."""
    wall = [Marker(f"w{k}", RefKind.ARROW, 3, 200 + 56 * k, 500, PIN, "R180", ref=0) for k in range(6)]
    late = Marker("late", RefKind.STUB, 3, 120, 500, PIN, ref=0)
    pairs = [(m, Stand(m.x, m.y, PIN, "R180", "W")) for m in wall] + [(late, Stand(120, 500, PIN, "R0", "E"))]
    assert not any(overlaps(_box_of(a), _box_of(b)) for a, b in itertools.pairwise(wall))
    got = _all(_stag(pairs, OPTIONS, AREA, _fed_by(pairs), {}))
    assert [(m.x, m.y) for m in got] == [(m.x, m.y) for m, _ in pairs]  # each at its anchor
    assert all(inside(_box_of(m), AREA) for m in got)
    assert any(overlaps(_box_of(a), _box_of(b)) for a, b in itertools.combinations(got, 2))


def test_a_two_end_tag_tied_in_page_row_and_column_is_ordered_by_the_pin_id() -> None:
    pins = {("S", "p2"): (1, 100, 200, "R0"), ("S", "p10"): (1, 300, 200, "R0")}
    env = replace(_env("E", "R0"), pins=pins, sides={("S", "p2", "R0"): "E", ("S", "p10", "R0"): "E"})
    pairs = stand_ref(env, star_two_tied())
    assert [m.end.pin for m, _ in pairs] == ["p2", "p10"]  # natural order, not input or text order


def test_a_bundle_arrow_stands_at_the_hull_end_on_its_own_poles_lane() -> None:
    """The arrow of a pin stands at the end of the lane of its `Attach.pole`, on its y: three poles, the net order not the pole order (R1338 G12)."""
    trunk = Trunk("f", 1, 100, 40, 500, 3, 0, ((40, 508), (80, 308), (120, 408)), step=8)
    pins = [PinRef("a", "1"), PinRef("b", "1"), PinRef("c", "1")]
    legs = tuple(Attach(None, 0, 0, p, pole, net=n) for p, pole, n in zip(pins, (2, 0, 1), ("fa", "fb", "fc"), strict=True))
    fan = Fan("f", ("fb", "fc", "fa"), (), legs, "H", 3, "S")
    env = replace(_env("E", "R0", (trunk,)), fans={"f": fan})
    ends = [RefEnd(1, "c1", p, 0) for p in pins]
    stands = [end_stand(env, Ref("f", RefKind.ARROW, (e,), 0), e, 0) for e in ends]
    boxes = [marker_box_at(s.x, s.y, OPTIONS, s.orient, (None, "tag")) for s in stands]
    step = OPTIONS.wiring_grid
    assert [(b.x, b.y + b.h // 2) for b in boxes] == [(408, 100 + 2 * step), (508, 100), (308, 100 + step)]


def test_a_stub_of_a_bundle_stands_on_its_own_poles_lane_not_the_first() -> None:
    """R2071: the stub of a pin on lane 1 of a two-lane bundle stands on that lane's y, where its drop ends, not on the trunk's first line."""
    trunk = Trunk("f", 1, 100, 40, 500, 2, 0, ((40, 508), (80, 508)), step=8)
    pin = PinRef("a", "1")
    fan = Fan("f", ("fa",), (), (Attach(None, 0, 0, pin, 1, net="fa"),), "H", 2, "S")
    env = replace(_env("E", "R0", (trunk,)), fans={"f": fan})
    end = RefEnd(1, "c1", pin, 0, StandClass.TRUNK_END)
    stand = end_stand(env, Ref("fa", RefKind.STUB, (end,), 0), end, 0)
    box = marker_box_at(stand.x, stand.y, OPTIONS, stand.orient, (None, "tag"))
    assert box.y + box.h // 2 == 100 + OPTIONS.wiring_grid


def test_a_marker_names_the_cut_of_its_reference() -> None:
    """R550: Marker.ref is the Ref's id, so a fan's two Refs are told apart downstream."""
    ((m, _),) = stand_ref(_env("E", "R0"), replace(STUB, id=4))
    assert m.ref == 4


def _bundle_of_cut_pins(count: int = 8, pole: int | None = None) -> PlacementProblem:
    """A box on one unit whose `count` south pins are lone nets cut at the pin, all lanes of one bundle fan."""
    box = box_sym(count)
    pins = tuple(PinRef("A1", f"p{i}") for i in range(1, count + 1))
    nets = tuple(
        replace(net(f"n{i}", f"A1.p{i}", crosses_unit=True), bundle=Bundle("b", i if pole is None else pole), cut=(CutEnd(pins[i - 1]),))
        for i in range(1, count + 1)
    )
    return PlacementProblem(AREA, (box,), nets, Facts(units=(Unit("U1", None, pins),), far_ends=conductors(nets)))


def test_one_stub_per_bundle_per_page() -> None:
    """R499: the eight lanes of one bundle fan end in one stub on the page, not one for each conductor."""
    prob = _bundle_of_cut_pins()
    cut = pipeline_fixtures.cut_of(prob, OPTIONS)
    markers = placed_marks(cut, place_pages(cut, prob, OPTIONS), prob, OPTIONS, {})[0]
    assert [m.kind for m in markers] == [RefKind.STUB]


def _pin_at(box: Box, dx: int = 0) -> Keep:
    """A point Keep inside the box: another net's pin."""
    return Keep("", Box(box.x + 1 + dx, box.y + 1, 0, 0), KeepKind.PIN, "other")


def test_no_stub_marker_on_another_nets_pin_or_lead_end() -> None:
    """R845: a slot whose box covers another net's pin is refused; the marker takes the next one."""
    pairs = stand_ref(_pair_env(), _pair_ref())
    first, second = _stag(pairs, OPTIONS, AREA, {}, {})
    assert isinstance(first, Marker)
    assert isinstance(second, Marker)
    keeps = {1: [_pin_at(_box_of(second))]}
    got = _stag(pairs, OPTIONS, AREA, keeps, {})
    assert got[0] == first
    assert isinstance(got[1], Marker)
    assert got[1] != second
    assert room(marker_box(got[1], OPTIONS), keeps[1]) == ()


def test_a_marker_whose_drawn_box_meets_a_pin_text_moves_off_it() -> None:
    """The stand test sees the texts the checker reads (TEXT_HIDES_TEXT): a pin string's ink."""
    pairs = stand_ref(_pair_env(), _pair_ref())
    first = _stag(pairs, OPTIONS, AREA, {}, {})[0]
    assert isinstance(first, Marker)
    drawn = marker_box(first, OPTIONS, drawn=True)
    got = _stag(pairs[:1], OPTIONS, AREA, {1: [Keep("", drawn, KeepKind.TEXT, "other", "other")]}, {})[0]
    assert isinstance(got, Marker)
    assert got != first
    assert not overlaps(marker_box(got, OPTIONS, drawn=True), drawn)


def test_a_placed_symbols_pin_text_is_a_keep_of_its_page() -> None:
    """Placed.texts are keeps of stage 8a, each owned by its symbol: the ledger the stand test reads."""
    prob = PLANTS["tag_chain"]()
    cut = pipeline_fixtures.cut_of(prob, OPTIONS)
    pl = place_pages(cut, prob, OPTIONS)
    ink = Box(1, 2, 3, 4)
    pg = pl.pages[0]
    pg = replace(pg, placed=tuple(replace(p, texts=(ink,)) if p.sym == "k00" else p for p in pg.placed))
    keeps = _all_keeps(mark_env(cut, replace(pl, pages=(pg,)), prob, OPTIONS), replace(pl, pages=(pg,)), prob, OPTIONS, {})
    assert [k for k in keeps[pg.page] if k.kind == KeepKind.TEXT] == [Keep("", ink, KeepKind.TEXT, "k00")]


@pytest.mark.rule("MARKER-FREE-SIDE")
def test_a_marker_with_every_slot_refused_stands_at_its_first_and_asks_room(monkeypatch: pytest.MonkeyPatch) -> None:
    """R845: pins of another net all along its side leave no slot: it stands at its first, inside the page, and asks room (R2411)."""
    pairs = stand_ref(_pair_env(), _pair_ref())
    lifted = _stag(pairs, OPTIONS, AREA, {}, {})[1]
    assert isinstance(lifted, Marker)
    box = _box_of(lifted)
    keeps = {1: [_pin_at(replace(box, y=y - 1)) for y in range(0, AREA.h, 8)]}
    refused = stagger(pairs, OPTIONS, AREA, keeps, {})[1]
    assert refused.marker == lifted
    assert isinstance(refused.ask, Demand)
    assert isinstance(_stag(pairs, OPTIONS, AREA, keeps, {"n": frozenset({"other"})})[1], Marker)
    prob = _bundle_of_cut_pins(8, pole=0)
    cut = pipeline_fixtures.cut_of(prob, OPTIONS)
    pl = place_pages(cut, prob, OPTIONS)
    assert placed_marks(cut, pl, prob, OPTIONS, {})[1] == ()
    wall = [Keep("", Box(x, y, 0, 0), KeepKind.PIN, "other") for x in range(0, AREA.w, 8) for y in range(0, AREA.h, 8)]
    monkeypatch.setattr("fransys_layout.core.text_markers.pin_keeps", lambda _env: {1: wall})
    marks, findings, asks, _ = placed_marks(cut, pl, prob, OPTIONS, {})
    assert marks
    assert findings == ()  # R6704.2: a stood marker is no finding; true meets are the drawn page's
    assert asks


def test_the_anchor_outlines_are_keeps_the_markers_clear(monkeypatch: pytest.MonkeyPatch) -> None:
    """R1786: the anchors stand before the markers, so an anchor box over every slot leaves the marker no place: it stands and asks room."""
    prob = _bundle_of_cut_pins()
    cut = pipeline_fixtures.cut_of(prob, OPTIONS)
    pl = place_pages(cut, prob, OPTIONS)
    assert placed_marks(cut, pl, prob, OPTIONS, {})[1] == ()
    wall = Keep("", Box(0, 0, AREA.w, AREA.h), KeepKind.ANCHOR, "K1")
    over = Anchored("K1", "1", 1, 0, 0, "R90", wall.box, (0, 0), ((0, 0), (0, 0)))
    monkeypatch.setattr("fransys_layout.core.text_markers.anchor_pages", lambda *_: ((over,), ()))
    marks, findings, asks, _ = placed_marks(cut, pl, prob, OPTIONS, {})
    assert marks
    assert findings == ()  # R6704.2: a stood marker is no finding; true meets are the drawn page's
    assert asks


@pytest.mark.rule("MARKER-FREE-SIDE")
def test_a_marker_fed_by_a_fixed_wire_stands_unmoved_at_its_stand_and_only_a_stand_off_the_page_is_refused() -> None:
    """R2210: a fixed wire ends at the stub's stand; another net's wire through its box leaves no slot: it stands there, unmoved."""
    pairs = [(m, st) for m, st in stand_ref(_pair_env(), _pair_ref())][:1]
    marker, stand = pairs[0]
    box = marker_box(marker, OPTIONS)
    through = Keep("", Box(box.x, box.y + 8, box.w, 0), KeepKind.WIRE, "other", None, None, ((box.x, box.y + 8), (box.x + box.w, box.y + 8)))
    own = Keep("", Box(marker.x - 40, marker.y, 40, 0), KeepKind.WIRE, "n", None, None, ((marker.x, marker.y), (marker.x - 40, marker.y)))
    fed = replace(marker, kind=RefKind.STUB)
    assert _stag([(fed, stand)], OPTIONS, AREA, {1: [through, own]}, {"n": frozenset({"n"})})[0] == fed
    assert _stag([(fed, stand)], OPTIONS, AREA, {1: [through]}, {"n": frozenset({"n"})})[0] != fed
    assert isinstance(_stag([(fed, stand)], OPTIONS, Size(1, 1), {1: [through, own]}, {"n": frozenset({"n"})})[0], Demand)


def test_a_boundary_stub_steps_straight_out_until_its_box_is_clear_of_a_foreign_wire() -> None:
    """R920: no fixed wire ends at the stand, so the stub lengthens along its pin's side (same row) and never bends; nothing is refused."""
    prob = _bundle_of_cut_pins(8, pole=0)
    cut = pipeline_fixtures.cut_of(prob, OPTIONS)
    pl = place_pages(cut, prob, OPTIONS)
    free = placed_marks(cut, pl, prob, OPTIONS, {})[0][0]
    box = marker_box(free, OPTIONS)
    across = Wire("foreign", free.page, ((box.x + box.w // 2, box.y - 8), (box.x + box.w // 2, box.y + box.h + 8)), "trunk")
    foreign = {free.page: Fixed(Drawn(wires=(across,)))}
    marks, findings, *_ = placed_marks(cut, pl, prob, OPTIONS, foreign)
    assert findings == ()
    assert [(m.kind, m.y, m.end) for m in marks] == [(RefKind.STUB, free.y, free.end)]
    assert marks[0].x != free.x  # R1007: the foreign wire blocks the first end, the stub takes the other


def test_a_wire_of_the_arrows_own_fan_blocks_it_like_any_foreign_wire() -> None:
    """R4767: an arrow is no more exempt than a stub (R1063): a wire of its own fan through its box moves it, as another net's does."""
    arrow = Marker("f", RefKind.ARROW, 1, 120, 500, PIN, "R180", ref=0)
    stand = Stand(120, 500, PIN, "R180", "W")

    def keeps(net: str) -> dict[int, list[Keep]]:
        wire = Wire(net, 1, ((88, 400), (88, 600)), "trunk")
        return {1: list(wire_keeps([wire]))}

    own = {"f": frozenset({"f", "g"})}
    assert _stag([(arrow, stand)], OPTIONS, AREA, keeps("g"), own) != [arrow]
    assert _stag([(arrow, stand)], OPTIONS, AREA, keeps("x"), own) != [arrow]


def test_a_leg_end_with_no_leg_line_stands_at_the_trunk_end_not_at_its_pin() -> None:
    """R3472: a LEG end with no leg stands at its pin and `legless_pins` names it; a TRUNK_END end stands at the trunk end."""
    trunk = Trunk("n", 1, 200, 200, 500, 1, 0, ((200, 500),), step=8)
    fan = Fan("n", ("n",), (Attach(None, 0, 0, PinRef("S", "p"), net="n"),), (), None, 1, "S")
    env = replace(_env("E", "R0"), pin_net={("S", "p"): "n"}, fans={"n": fan}, trunks={(1, "n"): (trunk,)})
    leg = Ref("n", RefKind.STUB, (RefEnd(1, "c", PinRef("S", "p"), 0, StandClass.LEG),), 0)
    assert end_stand(env, leg, leg.ends[0], 0) == pin_stand(env, PinRef("S", "p"), 1, leg)
    assert legless_pins(env, [leg]) == (PinRef("S", "p"),)
    ref = Ref("n", RefKind.STUB, (RefEnd(1, "c", PinRef("S", "p"), 0, StandClass.TRUNK_END),), 0)
    assert end_stand(env, ref, ref.ends[0], 0) == _lane_stand(env, trunk, (PinRef("S", "p"), "stub"), (), 0)
    assert legless_pins(env, [ref]) == ()


def test_a_trunk_end_stub_whose_lane_end_found_no_stand_is_marker_unplaced() -> None:
    """R4144 (MARKER-FREE-SIDE): a lane end that found no stand at placement is not stood on silently; the stub files REFERENCE_UNPLACED."""
    pin = PinRef("S", "p")
    fan = Fan("n", ("n",), (Attach(None, 0, 0, pin, net="n"),), (), None, 1, "S")
    trunk = Trunk("n", 1, 200, 200, 500, 1, 0, ((200, 500),), stood=((False, False),), step=8)
    env = replace(_env("E", "R0"), pin_net={("S", "p"): "n"}, fans={"n": fan}, trunks={(1, "n"): (trunk,)})
    ref = Ref("n", RefKind.STUB, (RefEnd(1, "c", pin, 0, StandClass.TRUNK_END),), 0)
    assert not end_stand(env, ref, ref.ends[0], 0).stood
    pairs = stand_ref(env, ref)
    got = stagger(pairs, OPTIONS, AREA, {}, {})
    assert [k.marker for k in got] == [None]
    assert [f.code for f in _missed(ref, pairs, got)] == ["REFERENCE_UNPLACED"]


@pytest.mark.parametrize(("reach", "end"), [(None, 300), (200, 200), (300, 300)], ids=["placed", "short", "full"])
def test_a_trunk_end_stub_stands_on_the_end_the_router_draws_the_trunk_to(reach: int | None, end: int) -> None:
    """MARKER-WIDEN-SHORT (R3990, R3995): the stub stands on its pin's `Trunk.reach` end, not on the placed one."""
    pin = PinRef("S", "p")
    fan = Fan("n", ("n",), (Attach(None, 0, 0, pin, net="n"),), (), None, 1, "S")
    got = () if reach is None else (Reach(1, 0, pin, 250, reach),)
    trunk = Trunk("n", 1, 500, 100, 300, 1, 0, ((100, 300),), reach=got, step=8)
    env = replace(_env("E", "R0"), fans={"n": fan}, trunks={(1, "n"): (trunk,)})
    key = (pin, "stub")
    assert _lane_stand(env, trunk, key, (), 0) == _lane_stand(_env("E", "R0"), replace(trunk, x1=end, lane_ends=((100, end),), reach=()), key, (), 0)


@pytest.mark.parametrize("case", ["hanging", "fed-foreign-wire", "fed-no-slot", "unfed-foreign-wire"])
@pytest.mark.rule("MARKER-FREE-SIDE")
def test_a_leg_stub_touches_a_hanging_box_and_a_fed_stub_steps_past_a_foreign_wire_and_stands_with_no_slot(case: str) -> None:
    """LEG-WALKED (layout-0591, R2222): a leg stub stands beside a hanging; fed it steps past a foreign wire on a lead (NEXT-SLOT),
    with no slot left it stands and reports; unfed it is refused."""
    pin = PinRef("a", "in")
    fans = {"f0": Fan("f0", ("n0",), (Attach("c", 0, 0, pin, 0, net="n0"),), (), "H", 1, "S")}
    trunks = [Trunk("f0", 1, 100, 40, 480, 1, 0, ((40, 480),), step=8)]
    free = leg_lines(trunks, fans, {pin: 0}, OPTIONS, ((), {}, None))["f0", 0, pin]
    hung = {"card": (Box(free[1][0] - 6, 100 + OPTIONS.wiring_grid, 12, 40),)}  # a planned tag at a card pin, over the free leg's drop
    lines = leg_lines(trunks, fans, {pin: 0}, OPTIONS, (leg_feet((), hung), {}, None))
    pins: dict[tuple[str, str], tuple[int, int, int, Orientation]] = {("a", "in"): (1, 40, 60, "R0")}
    sides: dict[tuple[str, str, Orientation], Side] = {("a", "in", "R0"): "S"}
    env = MarkEnv(
        OPTIONS, AREA, pins, sides, {(1, "f0"): tuple(trunks)}, fans, legs={1: {pin: 0}}, leg_lines={1: lines}, ranks={"a": 0}, columns={"c": (0,)}
    )
    ((stub, stand),) = stand_ref(env, Ref("n0", RefKind.STUB, (RefEnd(1, "c", pin, 0, StandClass.LEG),), 0))
    leg, edge = lines["f0", 0, pin], marker_box(stub, OPTIONS)
    fixed = [
        Keep("", Box(min(a[0], b[0]), min(a[1], b[1]), abs(b[0] - a[0]), abs(b[1] - a[1])), KeepKind.WIRE, "n0", None, None, (a, b))
        for a, b in itertools.pairwise(leg)
    ]
    foreign = [Keep("", Box(edge.x - 20, y := edge.y + edge.h // 2, 20, 0), KeepKind.WIRE, "n1", None, None, ((edge.x - 20, y), (edge.x, y)))]
    wall = [Keep("", Box(edge.x - 20, edge.y, 20, AREA.h), KeepKind.WIRE, "n1", None, None, ((edge.x - 20, edge.y), (edge.x - 20, AREA.h)))]
    unfed, wires = (
        case[0] == "u",
        hung_keeps(hung) if case == "hanging" else wall if case == "fed-no-slot" else foreign,
    )  # unfed: the stub may move, and with no room it is the Demand
    got = _stag([(stub, stand)], OPTIONS, Size(1, 1) if unfed else AREA, {1: [*wires, *([] if unfed else fixed)]}, {})
    if case == "fed-foreign-wire":  # the next free slot along its side, a lead from the stand to it
        assert isinstance(got[0], Marker)
        assert (got[0].leads, got[0].x, got[0].y > stub.y) == (((stub.net, (stub.x, stub.y)),), stub.x, True)
        assert got[0] == replace(stub, y=got[0].y, leads=((stub.net, (stub.x, stub.y)),))
        return
    assert isinstance(got[0], Demand) if unfed else got[0] == stub  # fed: the Marker stands at `first`


def test_a_marker_stands_beside_the_lanes_of_every_fan_that_meets_its_symbol() -> None:
    """R1007: the ring's arrows stand 48 apart beside each other's single-lane fans at one module; a fan at no shared symbol is another's."""

    def fan(net_: str, sym: str) -> Fan:
        return Fan(net_, (net_,), (Attach(None, 0, 0, PinRef(sym, "p"), net=net_),), (), None, 1, "S")

    env = replace(_env("E", "R0"), fans={n: fan(n, s) for n, s in (("a", "G1"), ("b", "G1"), ("c", "G2"))})
    assert bundle_nets(env, "a") == {"a", "b"}
    assert bundle_nets(env, "c") == {"c"}


def test_a_stub_stands_beside_a_sibling_fans_wire_never_on_it() -> None:
    """R1063: the bundle exemption is for the clearance margin; a sibling fan's wire through a stub's box refuses it."""
    marker, stand = stand_ref(_pair_env(), _pair_ref())[0]
    stub = replace(marker, kind=RefKind.STUB)
    box = marker_box(stub, OPTIONS)
    own = {"n": frozenset({"n", "other"})}

    def wire(x: int, y: int, w: int, h: int) -> Keep:
        return Keep("", Box(x, y, w, h), KeepKind.WIRE, "other", None, None, ((x, y), (x + w, y + h)))

    # R1522: a keep 0..2 thick through the box refuses the stub; beside it or on its edge shares no interior
    through = (wire(box.x - 4, box.y + box.h // 2, box.w + 8, 0), wire(box.x + 3, box.y - 4, 2, box.h + 8))
    off = (wire(box.x - 4, box.y - 2, box.w + 8, 0), wire(box.x, box.y - 4, 0, box.h + 8))
    assert all(_stag([(stub, stand)], OPTIONS, AREA, {1: [w]}, own)[0] != stub for w in through)
    assert all(_stag([(stub, stand)], OPTIONS, AREA, {1: [w]}, own) == [stub] for w in off)


@pytest.mark.rule("MARKER-FREE-SIDE")
def test_a_stub_slot_whose_lead_runs_through_a_body_is_refused() -> None:
    """R2281, KI-952: a foreign wire refuses the stand, a body the next slot, and the slot past it has a lead through that body."""
    marker, stand = stand_ref(_pair_env(), _pair_ref())[0]
    stub = replace(marker, kind=RefKind.STUB)
    box = marker_box(stub, OPTIONS)
    wire = Keep(
        "",
        Box(box.x - 4, box.y + box.h // 2, box.w + 8, 0),
        KeepKind.WIRE,
        "other",
        None,
        None,
        ((box.x - 4, box.y + box.h // 2), (box.x + box.w + 4, box.y + box.h // 2)),
    )
    wall = Keep("", Box(box.x - 4, box.y - box.h + 2, box.w + 8, box.h - 4), KeepKind.BODY, "H")  # the slot above the stand, never the one past it
    got = stagger([(stub, stand)], OPTIONS, AREA, {1: [wire, wall]}, {})[0]
    assert (got.marker, got.ask) == (stub, None)  # the past slot needs room: no Demand (R4247)


@pytest.mark.rule("MARKER-FREE-SIDE")
def test_markers_on_neighbouring_rows_whose_boxes_overlap_stand_one_box_apart() -> None:
    """KI-360: two markers whose across coordinate differs (200, 208) but whose boxes overlap are one group."""
    a, b = (Marker(n, RefKind.TAG, 3, x, y, PIN, "R0", lines=1, ref=0) for n, x, y in (("a", 200, 500), ("b", 208, 508)))
    pairs = [(a, Stand(200, 500, PIN, "R0", "E")), (b, Stand(208, 508, PIN, "R0", "E"))]
    assert overlaps(_box_of(a), _box_of(b))
    got = _all(_stag(pairs, OPTIONS, AREA, {}, {}))
    assert not overlaps(_box_of(got[0]), _box_of(got[1]))
    assert got[1].x - b.x == _box_of(a).w  # one box further out


def _across(box: Box) -> Keep:
    """A frame line (R900) running across `box`."""
    return Keep("", Box(box.x - 4, box.y + 1, box.w + 8, 2), KeepKind.OUTLINE, "U")


@pytest.mark.rule("UNIT-OUTLINE")
def test_a_foreign_marker_is_refused_inside_a_frame_and_a_members_stub_stands_across_its_line() -> None:
    """R1104 (1): a member of the frame's unit may stand on its line; a foreign stub is moved."""
    stub = Ref("n", RefKind.STUB, (RefEnd(1, "c", PinRef("S", "p")),), 0)
    free = _stag(stand_ref(_pair_env(), stub), OPTIONS, AREA, {}, {})[0]
    assert free is not None
    keeps = {1: [_across(_box_of(free))]}
    member = {"S": frozenset({"U"})}
    assert _stag(stand_ref(_pair_env(), stub), OPTIONS, AREA, keeps, member)[0] == free
    assert _stag(stand_ref(_pair_env(), stub), OPTIONS, AREA, keeps, {})[0] != free


@pytest.mark.rule("UNIT-OUTLINE")
def test_a_tag_of_a_member_of_the_frames_unit_stands_across_its_line() -> None:
    """R1104 (1): a marker of any kind on a member of the frame's unit stands on its line, unmoved."""
    tag = Ref("n", RefKind.TAG, (RefEnd(1, "c", PinRef("S", "p")),), 0)
    free = _stag(stand_ref(_pair_env(), tag), OPTIONS, AREA, {}, {})[0]
    assert free is not None
    keeps = {1: [_across(_box_of(free))]}
    assert _stag(stand_ref(_pair_env(), tag), OPTIONS, AREA, keeps, {"S": frozenset({"U"})}) == [free]


@pytest.mark.rule("UNIT-OUTLINE")
def test_a_marker_keeps_clear_of_the_frame_lines_the_placement_holds() -> None:
    """R900 UO6: the placement's frames are keeps for the markers; the marker stands off the line and its label box."""
    prob = _bundle_of_cut_pins(8, pole=0)
    cut = pipeline_fixtures.cut_of(prob, OPTIONS)
    framing = OutlineRoom(4, Box(2, 2, 48, 8), Size(64, 48))
    options = replace(OPTIONS, outline=framing)
    pl = place_pages(cut, prob, options)
    free = placed_marks(cut, pl, prob, options, {})[0][0]
    box = marker_box(free, options)
    frame = Outline("u", 1, Box(box.x - 20, box.y + box.h // 2, box.w + 40, 40), 0, Box(box.x - 18, box.y + box.h // 2 + 2, 48, 8))
    marks = placed_marks(cut, replace(pl, outlines=(frame,)), prob, options, {})[0]
    assert marks != ()
    assert marks[0] != free
    assert room(marker_box(marks[0], options), outline_keeps([frame], framing, 1)) == ()


def test_an_arrow_whose_lane_end_found_no_stand_is_refused_so_its_marker_is_unplaced() -> None:
    """layout-0507: `Trunk.stood` False at the end reaches `_slot`, which gives the arrow no slot."""
    ref = Ref("f", RefKind.ARROW, (RefEnd(1, "c1", PIN, 0), RefEnd(1, "c2", PIN, 1)), 0)
    first, second = _fan_env().trunks[(1, "f")]
    trunks = (replace(first, stood=((True, False),)), second)
    env = replace(_fan_env(), trunks={(1, "f"): trunks})
    marker, stand = stand_ref(env, ref)[0]
    assert stand.stood is False
    assert isinstance(_stag([(marker, stand)], OPTIONS, AREA, {}, {})[0], Demand)
    other = stand_ref(_fan_env(), ref)[0]
    assert _stag([other], OPTIONS, AREA, {}, {}) == [other[0]]


@pytest.mark.parametrize("names", [("A", "B"), ("Y", "Z"), ("B", "A")])
def test_the_order_of_ends_follows_the_rank_never_the_symbol_id_text(names) -> None:
    """Whatever the ids spell (a salt renames them), the end of the lower-ranked symbol stands first."""
    first, second = names
    env = replace(_env("E", "R0"), ranks={second: 0, first: 1}, columns={})
    ref = Ref("n", RefKind.STUB, (RefEnd(1, None, PinRef(first, "p")), RefEnd(1, None, PinRef(second, "p"))), 0)
    assert sorted(ref.ends, key=lambda e: _order(env, ref, e)) == [ref.ends[1], ref.ends[0]]


@pytest.mark.rule("LABEL-LADDER")
def test_a_marker_keeps_clear_of_a_label_the_round_before_stood() -> None:
    """A3: the labels of the round before are keeps of the marker stage, so a marker that would stand on one steps off it."""
    prob = _bundle_of_cut_pins(8, pole=0)
    cut = pipeline_fixtures.cut_of(prob, OPTIONS)
    pl = place_pages(cut, prob, OPTIONS)
    free = placed_marks(cut, pl, prob, OPTIONS, {})[0][0]
    label = AnnexBox("S", free.page, marker_box(free, OPTIONS, drawn=True), "TL")
    marks, findings, *_ = placed_marks(cut, pl, prob, OPTIONS, {free.page: Fixed(Drawn(), (label,))})
    assert findings == ()
    assert marks
    assert not any(overlaps(marker_box(m, OPTIONS, drawn=True), label.box) for m in marks)


def test_a_pair_marker_with_an_end_that_found_no_slot_stands_whole_or_not_at_all(monkeypatch: pytest.MonkeyPatch) -> None:
    """R1566: a tag keeps all its ends or none, so the writer never meets a half pair; one REFERENCE_UNPLACED is raised."""
    prob = _bundle_of_cut_pins()
    cut = pipeline_fixtures.cut_of(prob, OPTIONS)
    pair = Ref("n1", RefKind.TAG, tuple(RefEnd(1, None, PinRef("A1", f"p{i}")) for i in (1, 2)), 0)
    cut = replace(cut, spec=replace(cut.spec, reference_plan=(pair,)))
    real = stagger
    monkeypatch.setattr("fransys_layout.core.text_markers.stagger", lambda *a: [*real(*a)[:1], Standing(None, Demand("", 0, 16, "A1"))])
    marks, findings, *_ = placed_marks(cut, place_pages(cut, prob, OPTIONS), prob, OPTIONS, {})
    assert len(marks) in {0, 2}
    assert [f.code for f in findings] == ["REFERENCE_UNPLACED"]


@pytest.mark.rule("JOINTS")
@pytest.mark.parametrize("owner", ["other", "sibling"], ids=["foreign-trunk", "sibling-lane"])
def test_a_tag_with_a_trunk_under_its_pins_asks_the_room_of_the_clear_slot_past_it_and_stands(owner: str) -> None:
    """R2411, R4247, R6689: a wire, a sibling lane too, blocks the first slot, room cannot move it; the ask is the reach of the slot past it."""
    marker, stand = stand_ref(_pair_env(), _pair_ref())[0]
    box = marker_box(marker, OPTIONS)
    trunk = Keep(
        "",
        Box(box.x - 8, box.y + box.h // 2, box.w + 16, 0),
        KeepKind.WIRE,
        owner,
        None,
        None,
        ((box.x - 8, box.y + box.h // 2), (box.x + box.w + 8, box.y + box.h // 2)),
    )
    step = _stride(marker, stand, OPTIONS, [trunk], marker_box(marker, OPTIONS, drawn=True).h)  # the slot just past the trunk, not a whole step
    banded = replace(stand, band=(box.y, stand.y + box.h))  # the slot past the trunk is out of the row band: it only lacks room
    got = stagger([(marker, banded)], OPTIONS, AREA, {1: [trunk]}, {marker.net: frozenset({"sibling"})})[0]
    assert got.marker == marker
    assert got.ask is not None
    assert got.ask.room == _room(_moved(marker, banded, 1, step), banded, OPTIONS).room > _room(marker, banded, OPTIONS).room


@pytest.mark.rule("JOINTS")
def test_a_slot_past_a_sibling_lane_that_a_text_holds_is_not_asked_room_for() -> None:
    """R6728: the slot past the lane hits a text, so the room is not sized from it: the ask stays that of the first slot."""
    marker, stand = stand_ref(_pair_env(), _pair_ref())[0]
    box = marker_box(marker, OPTIONS)
    y = box.y + box.h // 2
    lane = Keep("", Box(box.x - 8, y, box.w + 16, 0), KeepKind.WIRE, "sibling", None, None, ((box.x - 8, y), (box.x + box.w + 8, y)))
    text = Keep("", Box(box.x, box.y - 12, box.w, 8), KeepKind.TEXT, "other")
    banded = replace(stand, band=(box.y, stand.y + box.h))
    got = stagger([(marker, banded)], OPTIONS, AREA, {1: [lane, text]}, {marker.net: frozenset({"sibling"})})[0]
    assert (got.marker, got.ask) == (marker, _room(marker, banded, OPTIONS))


@pytest.mark.rule("JOINTS")
def test_a_walk_past_sibling_lanes_that_finds_no_clear_slot_keeps_the_ask_of_the_first_slot() -> None:
    """R6728: a lane lies under every slot: the walk leaves the page, so no room is sized from it and the old answer stands."""
    marker, stand = stand_ref(_pair_env(), _pair_ref())[0]
    box = marker_box(marker, OPTIONS)
    x, foot = box.x + 4, box.y + box.h - 4
    lane = Keep("", Box(x, -AREA.h, 0, AREA.h + foot), KeepKind.WIRE, "sibling", None, None, ((x, -AREA.h), (x, foot)))
    got = stagger([(marker, stand)], OPTIONS, AREA, {1: [lane]}, {marker.net: frozenset({"sibling"})})[0]
    assert (got.marker, got.ask) == (marker, _room(marker, stand, OPTIONS))


@pytest.mark.rule("JOINTS")
@pytest.mark.rule("MARKER-FREE-SIDE")
def test_a_tag_pair_whose_second_end_has_no_clear_slot_inside_the_page_stands_whole(monkeypatch: pytest.MonkeyPatch) -> None:
    """R2411: a pair end with no clear slot stands at its first while its drawn box is inside the page: no end is dropped, no REFERENCE_UNPLACED."""
    prob = _bundle_of_cut_pins()
    cut = pipeline_fixtures.cut_of(prob, OPTIONS)
    pair = Ref("n1", RefKind.TAG, tuple(RefEnd(1, None, PinRef("A1", f"p{i}")) for i in (1, 2)), 0)
    cut = replace(cut, spec=replace(cut.spec, reference_plan=(pair,)))
    wall = [Keep("", Box(x, y, 0, 0), KeepKind.PIN, "other") for x in range(0, AREA.w, 8) for y in range(0, AREA.h, 8)]
    monkeypatch.setattr("fransys_layout.core.text_markers.pin_keeps", lambda _env: {1: wall})
    marks, findings, asks, _ = placed_marks(cut, place_pages(cut, prob, OPTIONS), prob, OPTIONS, {})
    assert (len(marks), findings) == (2, ())  # no end is dropped and none is reported
    assert asks


@pytest.mark.rule("JOINTS")
def test_a_tag_whose_box_meets_a_label_steps_off_it() -> None:
    """R3829: a label is ink the marker's box clears."""
    (marker, stand), *_ = stand_ref(_pair_env(), _pair_ref())
    marker, stand = replace(marker, y=marker.y + 400), replace(stand, y=stand.y + 400)
    box = marker_box(marker, OPTIONS)
    label = Keep("", Box(box.x, box.y + 4, box.w, 4), KeepKind.TEXT, "L:text")
    got = stagger([(marker, stand)], OPTIONS, AREA, {1: [label]}, {})[0].marker
    assert got is not None
    assert got != marker


def test_the_lone_kinds_are_the_one_end_references_in_a_fixed_order() -> None:
    """R4042: the surface name holds the kinds whose ends stand alone; a pair keeps all its ends or none."""
    from fransys_layout.core import LONE_KINDS

    assert LONE_KINDS == (RefKind.STUB,)
    assert {RefKind.TAG, RefKind.ARROW}.isdisjoint(LONE_KINDS)


def test_a_marker_that_meets_pin_text_slides_just_past_it_not_a_whole_box() -> None:
    """R4237: a slot held only by a reader text moves the marker to the text's edge on the wiring grid, not out by its whole drawn box."""
    (m, st), *_ = stand_ref(_pair_env(), _pair_ref())
    drawn = marker_box(m, OPTIONS, drawn=True)
    near = {"N": drawn.y + drawn.h - 2, "S": drawn.y - 6}.get(st.side)
    text = Box(drawn.x + 1, near, 5, 8) if near is not None else Box({"E": drawn.x - 4, "W": drawn.x + drawn.w - 2}[st.side], drawn.y + 1, 6, 5)
    got = stagger([(m, st)], OPTIONS, AREA, {m.page: [Keep("", text, KeepKind.TEXT, "far")]}, {})[0].marker
    assert got is not None
    assert 0 < abs(got.x - m.x) + abs(got.y - m.y) <= OPTIONS.wiring_grid
    assert not overlaps(marker_box(got, OPTIONS, drawn=True), text)


@pytest.mark.parametrize("name", PLANTS)
def test_the_keeps_a_marker_clears_hold_each_symbols_slot_ink_and_no_marker_stands_on_it(built, name: str) -> None:
    """A neighbour's slot text is ink: the marker keep set reads each symbol's `keepout`, and no placed marker overlaps one (TP4, R4325)."""
    cut, pl, placed = built[name]
    prob = PLANTS[name]()
    keeps = _all_keeps(mark_env(cut, pl, prob, OPTIONS), pl, prob, OPTIONS, {})
    ink = [k for ks in keeps.values() for k in ks if k.kind == KeepKind.KEEPOUT]
    assert len(ink) == sum(p.keepout is not None for pg in pl.pages for p in pg.placed) > 0
    assert not [
        (m, k)
        for m in placed
        for k in keeps[m.page]
        if k.kind == KeepKind.KEEPOUT and k.owner != m.end.sym and overlaps(marker_box(m, OPTIONS, drawn=True), k.box)
    ]


@pytest.mark.parametrize(
    ("kind", "at", "walks"),
    [
        (RefKind.ARROW, StandClass.PIN, False),
        (RefKind.TAG, StandClass.LEG, False),
        (RefKind.STUB, StandClass.TRUNK_END, True),
    ],
)
@pytest.mark.rule("MARKER-FREE-SIDE")
def test_a_fed_marker_on_a_marker_alone_walks_only_when_a_lead_follows_it(kind: RefKind, at: StandClass, *, walks: bool) -> None:
    """R6683: a fed marker no lead is drawn to stands where its wire ends; one with a lead steps out past the other marker."""
    marker = Marker(
        "n", kind, 1, 200, 500, PIN, "R180", stand=at, lines=int(kind is RefKind.TAG), ref=0
    )  # box west of x 200, its fixed wire from the east
    box = marker_box(marker, OPTIONS, drawn=True)
    feed = Keep("", Box(200, 500, 40, 0), KeepKind.WIRE, "n", None, None, ((200, 500), (240, 500)))
    other = Keep("", box, KeepKind.MARKER, "other")
    ctx = (OPTIONS, AREA, {1: [feed, other]}, ({"n": frozenset({"n"})}, frozenset()))
    got = _slot(marker, Stand(200, 500, PIN, "R180", "W"), 8, ctx)
    assert got.marker is not None
    assert (got.marker.x < marker.x) == walks
    assert bool(got.marker.leads) == (walks and kind is RefKind.STUB)  # a pin stand's lead is drawn from its pin (route_leads)


def _two_stubs_of_one_net() -> list[tuple[Marker, Stand]]:
    """Two stubs of net n at different stands on different sides (no stagger group), whose first slots overlap."""
    a = Marker("n", RefKind.STUB, 1, 200, 500, PIN, "R0", ref=0)
    b = Marker("n", RefKind.STUB, 1, 204, 496, PinRef("S", "q"), "R0", ref=0)
    return [(a, Stand(200, 500, PIN, "R0", "E")), (b, Stand(204, 496, PinRef("S", "q"), "R0", "N"))]


@pytest.mark.rule("MARKER-FREE-SIDE")
def test_two_stubs_of_one_net_at_different_stands_do_not_overlap() -> None:
    """R4676: a placed marker's keep is its own, not its net's: another stub of the same net clears it."""
    pairs = _two_stubs_of_one_net()
    assert overlaps(marker_box(pairs[0][0], OPTIONS, drawn=True), marker_box(pairs[1][0], OPTIONS, drawn=True))
    first, second = (s.marker for s in stagger(pairs, OPTIONS, AREA, {}, {"n": frozenset({"n"})}))
    assert first is not None
    assert second is not None
    assert not overlaps(marker_box(first, OPTIONS, drawn=True), marker_box(second, OPTIONS, drawn=True))


@pytest.mark.parametrize("kind", [KeepKind.TEXT, KeepKind.MARKER, KeepKind.WIRE])
@pytest.mark.rule("MARKER-FREE-SIDE")
def test_a_blocked_stub_steps_just_past_the_nearest_text_marker_or_wire_it_meets(kind: KeepKind) -> None:
    """STUB-NEXT-SLOT (R4735): the way on clears the nearest edge of any keep the slot hit, on the grid, so a window narrower than a box is found."""
    marker, stand = stand_ref(_pair_env(), _pair_ref())[0]
    stand, box = replace(stand, side="E"), marker_box(marker, OPTIONS, drawn=True)
    near, far = Box(box.x + 2, box.y, 4, 8), Box(box.x + 10, box.y, 4, 8)
    seen = [Keep("", near, kind, "other"), Keep("", far, kind, "other")]
    got = _stride(marker, stand, OPTIONS, seen, box.w)
    assert got == 8 < box.w  # past the nearer edge (x + 6) on the grid, not the farther one (x + 14), not a whole step
    assert _stride(marker, stand, OPTIONS, [], box.w) == box.w


@pytest.mark.parametrize("kind", [RefKind.TAG, RefKind.STUB])
@pytest.mark.rule("MARKER-FREE-SIDE")
def test_a_slot_or_lead_that_meets_a_foreign_wire_is_refused_for_every_marker_kind(kind: RefKind) -> None:
    """STUB-NEXT-SLOT (R4767): every marker kind is refused a slot box on a foreign wire and a lead along one; a lead crossing a wire is passed."""
    marker, stand = stand_ref(_pair_env(), _pair_ref())[0]
    marker, stand = replace(marker, kind=kind), replace(stand, side="E")
    box = marker_box(marker, OPTIONS)
    foreign = Keep(
        "", Box(box.x + 2, box.y - 8, 0, box.h + 16), KeepKind.WIRE, "other", None, None, ((box.x + 2, box.y - 8), (box.x + 2, box.y + box.h + 8))
    )
    assert _open(marker, OPTIONS, (), [foreign], frozenset({marker.net})) is False
    assert _open(marker, OPTIONS, (), [foreign._replace(owner=marker.net)], frozenset({marker.net})) is True
    lead = replace(marker, x=stand.x + 40)
    across = foreign._replace(box=Box(stand.x + 20, stand.y - 8, 0, 16), ends=((stand.x + 20, stand.y - 8), (stand.x + 20, stand.y + 8)))
    along = foreign._replace(box=Box(stand.x + 8, stand.y, 16, 0), ends=((stand.x + 8, stand.y), (stand.x + 24, stand.y)))
    into = foreign._replace(
        box=Box(stand.x + 16, stand.y - 16, 0, 16), ends=((stand.x + 16, stand.y - 16), (stand.x + 16, stand.y))
    )  # a T on the lead
    assert _lead_hit(lead, stand, OPTIONS, [into], frozenset({marker.net})) == (into,)
    assert _lead_hit(lead, stand, OPTIONS, [along], frozenset({marker.net})) == (along,)
    assert _lead_hit(lead, stand, OPTIONS, [across], frozenset({marker.net})) == ()
    tee = foreign._replace(box=Box(lead.x, lead.y - 8, 0, 16), ends=((lead.x, lead.y - 8), (lead.x, lead.y + 8)))  # R4793: the lead's end on a wire
    assert _lead_hit(lead, stand, OPTIONS, [tee], frozenset({marker.net})) == (tee,)
    assert _lead_hit(lead, stand, OPTIONS, [tee._replace(owner=marker.net)], frozenset({marker.net})) == ()
    assert _lead_hit(lead, stand, OPTIONS, [along._replace(owner=marker.net)], frozenset({marker.net})) == ()
    anchor = across._replace(box=Box(stand.x + 20, stand.y - 8, 8, 16), kind=KeepKind.ANCHOR, owner=marker.net)  # R6790: own anchors too
    assert _lead_hit(lead, stand, OPTIONS, [anchor], frozenset({marker.net})) == (anchor,)


@pytest.mark.rule("MARKER-FREE-SIDE")
def test_a_lead_through_another_reference_is_refused_but_not_the_reference_stepped_off() -> None:
    """R6704.1: a wire through a reference is ink on ink; the one that lies on the stand is the one a lead steps off (R6683)."""
    marker, stand = stand_ref(_pair_env(), _pair_ref())[0]
    stand, mine = replace(stand, side="E"), frozenset({marker.net})
    lead = replace(marker, x=stand.x + 200)
    far = Keep("", Box(stand.x + 150, stand.y - 8, 16, 16), KeepKind.MARKER, "other")
    assert _lead_hit(lead, stand, OPTIONS, [far], mine) == (far,)
    on_stand = far._replace(box=marker_box(replace(lead, x=stand.x, y=stand.y), OPTIONS))
    assert _lead_hit(lead, stand, OPTIONS, [on_stand], mine) == ()
    low = far._replace(box=Box(far.box.x, stand.y + 4, far.box.w, 40))  # clear of the first lane, across the lane 8 below it
    assert _lead_hit(lead, stand, OPTIONS, [low], mine) == ()
    bundle = replace(lead, leads=((lead.net, (stand.x, stand.y)), ("lane 2", (stand.x, stand.y + 8))))
    assert _lead_hit(bundle, stand, OPTIONS, [low], mine) == (low,)


@pytest.mark.rule("MARKER-FREE-SIDE")
def test_a_marker_with_no_clear_slot_stands_where_it_touches_only_a_clear_margin() -> None:
    """R6914: a text lies under its first slot and a margin under every slot: it steps on to the first slot clear of the text, not back onto it."""
    marker, stand = stand_ref(_pair_env(), _pair_ref())[0]
    marker, stand = replace(marker, kind=RefKind.STUB), replace(stand, side="E")
    box = marker_box(marker, OPTIONS, drawn=True)
    text = Keep("", Box(box.x + 2, box.y + 2, 8, 8), KeepKind.TEXT, "other")
    margin = Keep("", Box(box.x - 40, box.y + box.h, AREA.w, 8), KeepKind.FOOTPRINT, "other")
    got = stagger([(marker, stand)], OPTIONS, AREA, {1: [text, margin]}, {})[0].marker
    assert got is not None
    assert got.x > marker.x
    assert not overlaps(marker_box(got, OPTIONS, drawn=True), text.box)


def _table() -> dict[int, MarkerBoxes]:
    """A 1-line tag box of 8 x 8 and a 2-line one of 8 x 16."""
    one, two = (MarkerBoxes(b, b) for b in (marker_views(Box(0, -4, 8, 8)), marker_views(Box(0, -4, 8, 16))))
    return {1: one, 2: two}


@pytest.mark.parametrize(("ends", "lines"), [(2, 1), (3, 2), (4, 1)])
def test_a_tag_prints_the_lines_of_its_other_ends_and_its_box_is_that_many_lines(ends: int, lines: int) -> None:
    """ANNEX-ONE-LOOP A3 (b): one other end one line, two two lines, three or more one line; the box is the table's for those lines."""
    options = replace(OPTIONS, tag_table=_table())
    pins = {("S", f"p{i}"): (1, 100 + 8 * i, 200, "R0") for i in range(ends)}
    env = replace(_env("N", "R0"), options=options, pins=pins, sides={(s, p, "R0"): "N" for s, p in pins})
    ref = Ref("n", RefKind.TAG, tuple(RefEnd(1, "c", PinRef("S", f"p{i}")) for i in range(ends)), 0)
    got = [m for m, _ in stand_ref(env, ref)]
    assert {m.lines for m in got} == {lines}
    assert {marker_box(m, options).w * marker_box(m, options).h for m in got} == {64 * lines}


def test_a_lane_whose_own_marker_stands_at_its_end_is_no_lead_of_the_marker_that_stepped_past_it() -> None:
    """R4736, ANNEX-ONE-LOOP: a lane ending under the stepped marker's box leads to the marker standing at its own end, not to this one."""
    marker, stand = stand_ref(_pair_env(), _pair_ref())[0]
    box = marker_box(marker, OPTIONS)
    assert stand.side in "NS"  # the marker lines up along x: a lane ends at its y within the box's x span
    end = (box.x + box.w, marker.y)
    lane = Keep("", Box(end[0], end[1] - 16, 0, 16), KeepKind.WIRE, "lane", None, None, ((end[0], end[1] - 16), end))
    own = Keep("", marker_box(replace(marker, net="lane", x=end[0]), OPTIONS), KeepKind.MARKER, "lane@S.p/1,1", "lane")
    ctx = (OPTIONS, frozenset({"lane"}), frozenset())
    assert _lanes(marker, stand, [lane], ctx) == (("lane", end),)
    assert _lanes(marker, stand, [lane, own], ctx) == ()
    assert (
        _lanes(marker, stand, [lane], (*ctx[:2], frozenset({(marker.page, "lane", end)}))) == ()
    )  # a marker that stands there before it steps, whoever stands first


def test_two_fallback_pairs_of_one_net_stand_markers_of_two_refs() -> None:
    """R5264: the ends of one Ref, and no others, are one pair (Marker.ref): two lost links of one net give two."""
    q = PinRef("S", "q")
    placed = SimpleNamespace(page=1, placed=(SimpleNamespace(sym="S"),))
    cut = SimpleNamespace(flow=SimpleNamespace(columns=()), spec=SimpleNamespace(reference_plan=()))
    refs = fallback(cut, SimpleNamespace(pages=(placed,)), [Refused("n", (PIN, q)), Refused("n", (PIN, q))])  # ty: ignore[invalid-argument-type]  # stand-in cut and placement
    markers = [m for r in refs for m, _ in stand_ref(_pair_env(), r)]
    assert len({m.ref for m in markers[:2]} & {m.ref for m in markers[2:]}) == 0


STAND_CASES = {  # the rows folded into MARKER-FREE-SIDE keep their gate bodies as sub-cases
    "stagger": test_markers_on_neighbouring_rows_whose_boxes_overlap_stand_one_box_apart,
    "box-closed": test_a_stub_stands_beside_a_sibling_fans_wire_never_on_it,
}


@pytest.mark.rule("REFERENCE-SIDE")
@pytest.mark.parametrize(
    "case",
    [
        pytest.param(test_a_stub_slot_whose_lead_runs_through_a_body_is_refused, marks=pytest.mark.rule("MARKER-FREE-SIDE"), id="MARKER-FREE-SIDE"),
        pytest.param(
            test_a_marker_fed_by_a_fixed_wire_stands_unmoved_at_its_stand_and_only_a_stand_off_the_page_is_refused,
            marks=pytest.mark.rule("MARKER-STAND"),
            id="MARKER-STAND",
        ),
        *(pytest.param(body, id=f"MARKER-FREE-SIDE/{name}") for name, body in STAND_CASES.items()),
    ],
)
def test_reference_stand(case) -> None:
    """Class test of MARKER-FREE-SIDE: a marker stands clear of every wire and every other marker box."""
    case()


@pytest.mark.rule("REFERENCE-SIDE")
@pytest.mark.parametrize(
    "case",
    [
        pytest.param(
            test_an_arrow_stands_at_the_right_end_of_the_first_row_and_the_left_end_of_the_next, marks=pytest.mark.rule("TEXT-STAND"), id="TEXT-STAND"
        ),
    ],
)
def test_text_stand(case) -> None:
    """Class test of TEXT-STAND: a marker's text stands where its reference's kind puts it."""
    case()


def test_two_neighbour_flags_never_turn_into_each_other() -> None:
    """R7458: the first flag in order turns; the second is tested against the first where it now stands, so it stays."""
    boxes: dict[Orientation, Box] = {
        "R270": Box(-9, -20, 10, 20),
        "MR90": Box(-1, -20, 10, 20),
        "R90": Box(-1, 0, 10, 20),
        "MR270": Box(-9, 0, 10, 20),
    }
    options = replace(OPTIONS, marker_boxes={(None, "stub"): MarkerBoxes(boxes, boxes)}, marker_mirrors={"R270": "MR90", "R90": "MR270"})
    north = Marker("a", RefKind.STUB, 1, 100, 100, PinRef("A", "p"), "R270", ref=0)
    south = replace(north, net="b", x=112, y=80, end=PinRef("B", "p"), orient="R90", ref=1)
    walls = wire_keeps([Wire("w", 1, ((x, 80), (x, 100)), "straight") for x in (95, 117)])
    assert [m.orient for m in sided((north, south), {1: walls}, options, AREA)] == ["MR90", "R90"]
    assert [m.orient for m in sided((south, north), {1: walls}, options, AREA)] == ["MR270", "R270"]
    assert sided((north, south), {}, options, AREA) == (north, south)
