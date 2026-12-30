"""PageEnv.hangings: one Hanging per drawn thing at a pin, built once per page (layout-0395)."""

from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace
from typing import Any
lazy from collections.abc import Mapping

import pytest
from options_fixtures import core_options
from turn_fixtures import marker_views

from fransys_layout.core import Facts, PlacementProblem, Unit
from fransys_layout.core.band import arrow_box, split_stand
from fransys_layout.core.cut_drawn import cut_splits, cut_stands, stand_pins
from fransys_layout.core.flow_values import Attach, Fan
from fransys_layout.core.geometry import marker_box, marker_box_at, shift, sized, tagged, union
from fransys_layout.core.hang_build import page_hangings
from fransys_layout.core.hangings import hanging_keep
from fransys_layout.core.outputs import Marker
from fransys_layout.core.place_env import page_envs
from fransys_layout.core.route_env import pin_sides
from fransys_layout.core.sides import SIDE_STEP
from fransys_layout.core.text_ends import abut
from fransys_layout.core.values import (
    Anchor,
    Box,
    Leg,
    MarkerBoxes,
    Options,
    Orientation,
    PinRef,
    Pose,
    Ref,
    RefEnd,
    RefKind,
    Side,
    StandClass,
)

from .conftest import MARKER, MARKERS
from .cut_fixtures import AREA, box_sym, elem, free
from .cut_fixtures import net as cut_net
from .flow_builders import conductors, net, poles
from .pipeline_fixtures import cut_of
from .turn_fixtures import views_of

OPTIONS = core_options(
    marker_boxes=MARKERS,
)


def _env():
    syms = (box_sym(1), poles("L", 2))
    nets = (net("n1", "A1.p1", "L.n0"), net("n2", "A1.p1", "L.n1"))
    prob = PlacementProblem(AREA, syms, nets, facts=Facts(far_ends=conductors(nets)))
    (env,) = page_envs(cut_of(prob, OPTIONS), prob, OPTIONS)
    return env


def test_a_page_with_no_ref_and_no_anchor_has_no_hangings() -> None:
    env = _env()
    assert env.hangings == {}


def _kind_boxes(kind: RefKind, options: Options) -> dict[tuple[str, str, str], tuple[Side, Box]]:
    """For a free symbol's pins n and e: (sym, pin, orient) -> (side, box_rel) of its hanging."""
    prob = PlacementProblem(AREA, (free("H"),), (), facts=Facts(far_ends=()))
    ends = tuple(RefEnd(1, None, PinRef("H", p)) for p in ("n", "e"))
    found = page_hangings([Ref("n1", kind, ends, 0)], prob, options, (1, frozenset(), {}, {}))
    return {key: (hs[0].side, hs[0].box_rel) for key, hs in found.items()}


def _marker_at(key: tuple[str, str, str], side: Side, kind: RefKind) -> Box:
    """The marker box turned to face `side`, its near edge at the pin: the test's own arithmetic."""
    sym, pin, _ = key
    box = marker_box_at(0, 0, OPTIONS, OPTIONS.marker_facing[side], (PinRef(sym, pin), str(kind)))
    depth = {"E": -box.x, "W": box.x + box.w, "S": -box.y, "N": box.y + box.h}[side]
    dx, dy = SIDE_STEP[side]
    return shift(box, dx * depth, dy * depth)


def _pose(i: int) -> Pose:
    return Pose("R0", (0, 0), Box(i, 2 * i, 7, 9), (0, 0))


POSES: tuple[tuple[Side, Pose], ...] = (
    ("N", _pose(0)),
    ("E", _pose(1)),
    ("S", _pose(2)),
    ("W", _pose(3)),
)


def _b2_hangings(options: Options = OPTIONS):
    """A tag (twice), star, stub (twice) and an arrow on page 1, a tag on page 2, one anchor."""
    pin = {k: PinRef("H", k) for k in "nesw"}
    page = 1

    def ref(kind: RefKind, *ends: RefEnd) -> Ref:
        return Ref("n1", kind, ends, 0)

    refs = [
        ref(RefKind.TAG, RefEnd(page, None, pin["n"]), RefEnd(2, None, pin["n"])),
        ref(RefKind.TAG, RefEnd(page, None, pin["n"])),
        ref(RefKind.STUB, RefEnd(page, None, pin["e"])),
        ref(RefKind.STUB, RefEnd(page, None, pin["w"])),
        ref(RefKind.ARROW, RefEnd(page, None, pin["e"])),
    ]
    prob = PlacementProblem(AREA, (free("H"),), (), facts=Facts(far_ends=()), anchors=(Anchor(pin["n"], POSES),))
    return prob, refs, page_hangings(refs, prob, options, (page, frozenset({"H"}), {}, {}))


def test_every_drawn_thing_has_exactly_one_hanging() -> None:
    prob, _, found = _b2_hangings()
    sides = pin_sides(prob)
    kinds = {"n": ["tag", "tag", "anchor"], "e": ["stub"], "s": [], "w": ["stub"]}
    for (sym, pin, orient), side in sides.items():
        assert [h.kind for h in found.get((sym, pin, orient), ())] == kinds[pin], (pin, orient)
        assert all(h.side == side and h.pin == PinRef(sym, pin) for h in found.get((sym, pin, orient), ()))


def test_each_box_is_its_marker_box_or_its_pose_outline_and_keeps_at_the_pin() -> None:
    _, _, found = _b2_hangings()
    for key, hs in found.items():
        for h in hs:
            if h.kind == "anchor":
                assert h.box_rel == dict(POSES)[h.side].outline
            else:
                assert h.box_rel == _marker_at(key, h.side, RefKind(h.kind))
            keep = hanging_keep(h, (10, 20), "H", None)
            assert keep.box == shift(h.box_rel, 10, 20)


def test_an_arrow_and_another_pages_end_get_no_hanging() -> None:
    _, _, found = _b2_hangings()
    assert "arrow" not in {h.kind for hs in found.values() for h in hs}
    assert [h.kind for h in found[("H", "n", "R0")]].count("tag") == 2


def test_page_hangings_over_a_real_cut_count_the_non_arrow_ends_and_anchors() -> None:
    syms = [elem("k1", 700, 700), elem("k2", 700, 700)]  # a page each, a conductor out of the set at each: a tag between them
    out = tuple((PinRef(k, "n"), PinRef("out", k)) for k in ("k1", "k2"))
    facts = Facts(units=(Unit("U1", None, tuple(a for a, _ in out)),), far_ends=out, groups=out)
    prob = PlacementProblem(AREA, tuple(syms), (cut_net("m", "k1.n", "k2.n", crosses_unit=True),), facts=facts)
    cut = cut_of(prob, OPTIONS)
    envs = page_envs(cut, prob, OPTIONS)
    assert len(envs) == 2
    counts = []
    for env in envs:
        ends = [e for r in env.refs if r.kind is not RefKind.ARROW for e in r.ends if e.page == env.plan.page]
        found = sum(len(hs) for (_, _, o), hs in env.hangings.items() if o == "R0")
        counts.append((found, sum(e.stand is StandClass.PIN for e in ends), len(ends)))
    assert all(f == pins for f, pins, _ in counts)  # an end at a trunk end hangs at no pin
    assert sum(f for f, _, _ in counts) > 0


def test_a_tags_hanging_box_is_the_route_obstacle_box_of_the_marker_standing_there() -> None:
    """layout-0406: one tag box for the hanging and the route obstacle, the one its lines name."""
    wide = {o: Box(b.x, b.y, b.w + 20, b.h + 20) for o, b in MARKER.items()}
    options = replace(OPTIONS, tag_table={**OPTIONS.tag_table, 1: MarkerBoxes(wide, wide)})
    boxes = _kind_boxes(RefKind.TAG, options)
    assert boxes
    for (sym, pin, _), (side, box) in boxes.items():
        end = PinRef(sym, pin)
        stand = abut(tagged(options, 1), side, 0, 0, (end, "tag"))
        tag = Marker("n1", RefKind.TAG, 1, stand.x, stand.y, end, stand.orient, lines=1, ref=0)
        assert box == marker_box(tag, options, drawn=True)
        assert box == marker_box(tag, options)


def test_a_mixed_pins_hanging_stands_at_a_vertical_sibling_and_stays_at_a_horizontal_one() -> None:
    """R548, R829: `Hanging.pin` is the xy pin; `stand_pins` keeps the sibling's side only where it is vertical."""
    pin = {k: PinRef("H", k) for k in "news"}
    far = {k: PinRef("F", k) for k in "news"}
    refs = [Ref("n1", RefKind.STUB, (RefEnd(1, None, pin["w"]),), 0)]
    prob = PlacementProblem(AREA, (free("H"),), (), facts=Facts(far_ends=()))
    undrawn = [(pin["w"], far["w"])]
    vertical = stand_pins([*undrawn, (pin["w"], far["e"])], ([(pin["w"], far["e"])], (), ()), prob.symbols, lanes=())
    placed = page_hangings(refs, prob, OPTIONS, (1, frozenset({"H"}), vertical, {}))
    assert {(k[1], h.pin.pin, h.side in "NS") for k, hs in placed.items() for h in hs} == {("n", "n", True)}
    pairs = [(pin[k], far[k]) for k in "nsw"]
    horizontal = stand_pins([*pairs, (pin["w"], far["e"])], (pairs, (), ()), prob.symbols, lanes=())
    placed = page_hangings(refs, prob, OPTIONS, (1, frozenset({"H"}), horizontal, {}))
    assert {(k[1], h.pin.pin) for k, hs in placed.items() for h in hs} == {("w", "w")}


def test_a_mixed_pin_stands_at_the_first_free_vertical_pin_though_a_horizontal_one_comes_first() -> None:
    """R829: with `n` and `w` drawn, `e` (horizontal) comes before `s` in pin order; the stand takes `s`, not the pin itself."""
    pin = {k: PinRef("H", k) for k in "news"}
    far = {k: PinRef("F", k) for k in "news"}
    prob = PlacementProblem(AREA, (free("H"),), (), facts=Facts(far_ends=()))
    pairs = [(pin["n"], far["n"]), (pin["w"], far["w"])]
    got = stand_pins([*pairs, (pin["w"], far["e"])], (pairs, (), ()), prob.symbols, lanes=())
    assert got[pin["w"]]["R0"] == pin["s"]


def test_stand_pins_takes_the_sibling_sides_as_an_option() -> None:
    """CCO-1: the vertical sibling is the default option value; `sides` names another set and the stand follows it."""
    pin = {k: PinRef("H", k) for k in "news"}
    far = {k: PinRef("F", k) for k in "news"}
    prob = PlacementProblem(AREA, (free("H"),), (), facts=Facts(far_ends=()))
    pairs = [(pin["n"], far["n"]), (pin["w"], far["w"])]
    args = ([*pairs, (pin["w"], far["e"])], (pairs, (), ()), prob.symbols)
    assert stand_pins(*args, lanes=())[pin["w"]]["R0"] == pin["s"]
    assert stand_pins(*args, sides=frozenset("E"), lanes=())[pin["w"]]["R0"] == pin["e"]


def test_a_fan_wired_pin_with_a_stub_is_mixed_on_every_symbol_free_sided_or_plain() -> None:
    """R971: a fan-wired pin that stands a stub stands at the free vertical pin, else has none (a ONE-SIDED-PIN leg)."""
    syms = (free("H"), elem("P"))
    attach = {sym: Attach(None, 0, 0, PinRef(sym, "n" if sym == "H" else "s"), net="n1") for sym in ("H", "P")}
    fan = Fan("f", ("n1",), tuple(attach.values()), (), None, 1, "N")
    far = PinRef("F", "x")
    got = stand_pins([(a.pin, far) for a in attach.values()], ((), (fan,), {a.pin for a in attach.values()}), syms, lanes=())
    assert set(got) == {a.pin for a in attach.values()}
    assert got[attach["H"].pin]["R0"] == PinRef("H", "s")
    assert got[attach["P"].pin] == {"R0": None, "R180": None}
    assert stand_pins([(a.pin, far) for a in attach.values()], ((), (fan,), ()), syms, lanes=()) == {}
    pair = (PinRef("H", "n"), PinRef("G", "y"))
    sibling_fan = Fan("g", ("n2",), (Attach(None, 0, 0, PinRef("H", "s"), net="n2"),), (), None, 1, "N")
    got = stand_pins([pair, (pair[0], far)], ([pair], (sibling_fan,), ()), (free("H"),), lanes=())
    assert got[pair[0]]["R0"] == PinRef("H", "s")  # a paired mixed pin stands at the sibling the pairs leave free, a fan pin or not


@pytest.mark.parametrize(("routed", "lane", "at"), [("n", "s", "n"), ("n", "", "s"), ("ne", "e", "s")])
def test_a_mixed_pin_stands_at_itself_only_when_each_drawn_wire_of_it_leaves_a_sibling(routed: str, lane: str, at: str) -> None:
    """R7297: `n` has an undrawn conductor. `routed` pins have a drawn pair; `lane` is the port the column's lane wire leaves."""
    pairs = [(PinRef("H", k), PinRef("B", k)) for k in routed]
    lanes = [(PinRef("H", k), PinRef("B", "n" if k == "s" else k)) for k in lane]
    far = [*pairs, (PinRef("H", "n"), PinRef("F", "x"))]
    got = stand_pins(far, (pairs, (), ()), (free("H"),), lanes=lanes)
    assert got[PinRef("H", "n")]["R0"] == PinRef("H", at)


def test_cut_stands_stands_a_fan_pin_on_the_cuts_carried_pins() -> None:
    """FAN-FACT-ONE-HOME: `cut_stands` reads the cut's `carried` fact; a fan pin outside it stands nothing, one in it stands as `stand_pins` does."""
    attach = Attach(None, 0, 0, PinRef("H", "n"), net="n1")
    fan = Fan("f", ("n1",), (attach,), (), None, 1, "N")
    far = PinRef("F", "x")
    problem = PlacementProblem(AREA, (free("H"),), (), facts=Facts(far_ends=((attach.pin, far),)))

    def stands(carried: frozenset[PinRef]) -> dict[PinRef, dict[Orientation, PinRef | None]]:
        flow = SimpleNamespace(fans=(fan,), cross_links=(), columns=())
        return cut_stands(problem, SimpleNamespace(spec=SimpleNamespace(drawn=(), carried=carried), flow=flow))  # ty: ignore[invalid-argument-type] read fields

    assert stands(frozenset()) == {}
    assert stands(frozenset({attach.pin}))[attach.pin]["R0"] == PinRef("H", "s")


def _split_options(lines: int) -> Options:
    """`OPTIONS` where a stub of the far pins `P1` and `P2` is `lines` lines of one width tall, the box it prints."""
    box = Box(0, -8 * lines, 48, 16 * lines)
    return replace(OPTIONS, stub_lines={(_SPLIT, f): (1,) for f in _FAR}, stub_table={(1, 2): marker_views(box)}) if lines > 1 else OPTIONS


_SPLIT, _FAR = PinRef("H", "s"), (PinRef("F", "1"), PinRef("F", "2"))
_GRID = OPTIONS.wiring_grid


@pytest.mark.rule("MARKER-FREE-SIDE")
def test_a_wire_that_turns_at_the_dot_lets_the_reference_stand_straight_on_two_grids_out() -> None:
    assert split_stand(OPTIONS, "S", (_SPLIT, "stub"), leg=Leg(0)) == (None, (0, 2 * _GRID))


@pytest.mark.parametrize("lines", [1, 2])
@pytest.mark.rule("MARKER-FREE-SIDE")
def test_a_wire_that_runs_on_sends_the_reference_aside_by_the_fewest_grids_that_clear_its_box(lines: int) -> None:
    options = _split_options(lines)
    corner, stand = split_stand(sized(options, (_SPLIT, "stub"), (), _FAR), "S", (_SPLIT, "stub"), leg=Leg(1))
    box = arrow_box(sized(options, (_SPLIT, "stub"), (), _FAR), "S", *stand, (_SPLIT, "stub"))
    assert corner == (stand[0], _GRID)  # sideways, then one grid on
    assert stand[1] == 2 * _GRID
    assert box.x >= 0  # clear of the wire
    assert stand[0] == _GRID or box.x < _GRID  # one grid less would not clear
    assert stand[0] == lines * _GRID  # one line: 1 grid; two lines: 2 grids


@pytest.mark.rule("MARKER-FREE-SIDE")
def test_two_split_pins_16_g_apart_keep_their_references_off_each_others_wire() -> None:
    fit = sized(OPTIONS, (_SPLIT, "stub"), (), _FAR)
    boxes = []
    for x, way in ((0, -1), (16, 1)):  # each S pin's wire runs straight down at its x, and the two legs go outward
        corner, stand = split_stand(fit, "S", (_SPLIT, "stub"), leg=Leg(way))
        boxes.append(box := shift(arrow_box(fit, "S", *stand, (_SPLIT, "stub")), x, 0))
        assert corner is not None
        assert not min(x, x + corner[0]) <= 16 - x <= max(x, x + corner[0]), "the leg from the dot to its corner stays off the next pin's line"
        assert not box.x < 16 - x < box.x + box.w, "the box stays off the next pin's line"
    assert boxes[0].x + boxes[0].w <= boxes[1].x, "the two references' boxes do not overlap"


@pytest.mark.parametrize("lines", [1, 2])
@pytest.mark.parametrize("way", [0, 1, -1])
@pytest.mark.rule("MARKER-FREE-SIDE")
def test_the_hung_box_of_a_split_holds_the_box_drawn_at_its_stand(lines: int, way: int) -> None:
    options, prob = _split_options(lines), PlacementProblem(AREA, (free("H"),), (), facts=Facts(far_ends=()))
    stands = {_SPLIT: {o: None for _, _, o in pin_sides(prob)}}
    end = RefEnd(1, None, _SPLIT, far=_FAR)
    found = page_hangings(
        [Ref("n1", RefKind.STUB, (end,), 0)], prob, options, (1, frozenset(), stands, {_SPLIT: dict.fromkeys(stands[_SPLIT], Leg(way))})
    )
    hung = [h for hs in found.values() for h in hs]
    assert hung
    fit = sized(options, (_SPLIT, "stub"), (), _FAR)
    for h in hung:
        box = arrow_box(fit, h.side, *split_stand(fit, h.side, (_SPLIT, "stub"), leg=Leg(way))[1], (_SPLIT, "stub"))
        assert union(h.box_rel, box) == h.box_rel


def _ways(splits: dict[PinRef, Mapping[Orientation, Leg]]) -> dict[PinRef, set[int]]:
    """Each split pin's ways over its orientations: 0 where the wire turns at the dot."""
    return {pin: {leg.way for leg in legs.values()} for pin, legs in splits.items()}


def _splits(stands: Any, cut: Any, symbols: tuple[Any, ...], nets: tuple[Any, ...] = ()) -> dict[PinRef, Mapping[Orientation, Leg]]:
    """`cut_splits` over a fake cut of no card block unless the cut names one."""
    cut.blocks = getattr(cut, "blocks", SimpleNamespace(blocks=()))
    return cut_splits(stands, cut, PlacementProblem(AREA, symbols, nets, facts=Facts(far_ends=())), OPTIONS)


@pytest.mark.parametrize("tagged_link", [True, False])
@pytest.mark.rule("MARKER-FREE-SIDE")
def test_a_drawn_cross_link_turns_the_wire_of_a_split_pin(*, tagged_link: bool) -> None:
    link = SimpleNamespace(ends=(SimpleNamespace(pin=_SPLIT),), tagged=tagged_link)
    tag = Ref("n1", RefKind.TAG, (RefEnd(1, None, _SPLIT, far=_FAR),), 0)
    cut: Any = SimpleNamespace(
        flow=SimpleNamespace(fans=(), columns=(), cross_links=(link,)), spec=SimpleNamespace(reference_plan=(tag,), drawn=frozenset())
    )
    stands: Any = {pin: {"R0": None} for pin in (_SPLIT, PinRef("H", "n"))}  # `H.n` has no reference end: no leg to make
    splits = _splits(stands, cut, (free("H"),))
    assert _ways(splits) == {_SPLIT: {int(tagged_link)}}  # one split pin alone keeps the right-hand side


@pytest.mark.rule("MARKER-FREE-SIDE")
def test_a_fan_pin_splits_only_when_it_has_a_wire_and_no_free_side() -> None:
    pins = tuple(PinRef(s, "n") for s in ("H", "E", "G", "A", "W", "B"))  # `free` leaves by any side, `elem` only by its own; `B` has no wire
    refs = tuple(Ref("n1", RefKind.TAG, (RefEnd(1, None, pin, far=_FAR), RefEnd(1, None, PinRef("T", pin.sym))), i) for i, pin in enumerate(pins))
    refs += (Ref("n2", RefKind.ARROW, (RefEnd(1, None, pins[3]),), 4),)  # `A` has no ink pair: the arrow's wire is its own
    fan, wrapped = (
        SimpleNamespace(id=i, attached=tuple(SimpleNamespace(pin=pin) for pin in of)) for i, of in (("f", (*pins[:4], pins[5])), ("w", pins[4:5]))
    )
    drawn = frozenset(
        {(pins[0], _FAR), (pins[1], _FAR), (pins[4], _FAR), (pins[2], _FAR), (pins[2], PinRef("T", "G"))}
    )  # `G`'s tag stands for a drawn one
    cut: Any = SimpleNamespace(
        flow=SimpleNamespace(fans=(fan, wrapped), columns=(), cross_links=()), spec=SimpleNamespace(reference_plan=refs, drawn=drawn), row_tags={"w"}
    )
    splits = _splits({}, cut, (free("H"), elem("E"), elem("G"), elem("A"), elem("W"), elem("B")))
    assert _ways(splits) == {pins[1]: {1}, pins[3]: {1}}


@pytest.mark.parametrize(("free_sided", "one_net"), [(True, True), (False, True), (False, False)])
@pytest.mark.rule("MARKER-FREE-SIDE")
def test_a_reference_on_a_pin_a_lane_wire_holds_splits_off_the_wire(*, free_sided: bool, one_net: bool) -> None:
    held, low, away = PinRef("H", "s"), PinRef("E", "n"), PinRef("T", "H")
    cells = tuple(SimpleNamespace(sym=s, top_pin="n", bottom_pin="s") for s in "HE")
    column: Any = SimpleNamespace(id="c", lanes=(SimpleNamespace(cells=cells),), heads=(), feet=(), box_pins=())
    tag = Ref("n1", RefKind.TAG, (RefEnd(1, None, held, far=_FAR), RefEnd(1, None, away)), 0)
    cut: Any = SimpleNamespace(
        flow=SimpleNamespace(fans=(), columns=(column,), cross_links=()),
        spec=SimpleNamespace(reference_plan=(tag,), drawn=frozenset({(held, low), (low, held)})),
        row_tags=frozenset(),
    )
    nets = (cut_net("1", "H.s", "E.n"),) if one_net else (cut_net("1", "H.s"), cut_net("2", "E.n"))
    splits = _splits({}, cut, (free("H") if free_sided else elem("H"),), nets)
    assert _ways(splits) == ({held: {1}} if one_net else {})


def _split_box_pins(sym: Any, count: int, blocks: tuple[Any, ...] = (), columns: tuple[Any, ...] = ()) -> dict[PinRef, Mapping[Orientation, Leg]]:
    """`cut_splits` of a box whose first `count` pins each split a tag off their wire."""
    pins = tuple(PinRef("A1", f"p{i}") for i in range(1, count + 1))
    refs = tuple(Ref("n1", RefKind.TAG, (RefEnd(1, None, pin, far=_FAR),), i) for i, pin in enumerate(pins))
    flow = SimpleNamespace(fans=(), columns=columns, cross_links=())
    cut: Any = SimpleNamespace(flow=flow, spec=SimpleNamespace(reference_plan=refs, drawn=()), blocks=SimpleNamespace(blocks=blocks))
    return _splits({pin: {"R0": None} for pin in pins}, cut, (sym,))


@pytest.mark.parametrize(("count", "ways"), [(1, [1]), (2, [-1, 1]), (3, [-1, 1, 1]), (4, [-1, -1, 1, 1])])
@pytest.mark.rule("MARKER-FREE-SIDE")
def test_the_split_pins_of_one_side_go_outward_from_their_middle(count: int, ways: list[int]) -> None:
    splits = _split_box_pins(box_sym(count), count)
    assert [splits[PinRef("A1", f"p{i}")]["R0"].way for i in range(1, count + 1)] == ways


@pytest.mark.parametrize(("held", "ways"), [((), [1, 1, 1, 1]), (("p1", "p2"), [-1, 1, 1, 1])])
@pytest.mark.rule("MARKER-FREE-SIDE")
def test_a_pin_of_a_solved_pitch_goes_right_and_two_pins_on_one_column_step_outward(held: tuple[str, ...], ways: list[int]) -> None:
    card = SimpleNamespace(id="b", anchor="A1", holds_box=True, columns=("k",), pin_edges=tuple((f"p{i}", "S") for i in range(1, 5)))
    column = SimpleNamespace(
        id="k",
        box_pins=tuple(SimpleNamespace(pin=PinRef("A1", pin), lane=i) for i, pin in enumerate(held)),
        lanes=tuple(SimpleNamespace(offset=16 * i, cells=()) for i in range(len(held))),
        heads=(),
        feet=(),
    )
    splits = _split_box_pins(box_sym(4), 4, (card,), (column,) if held else ())
    assert [splits[PinRef("A1", f"p{i}")]["R0"].way for i in range(1, 5)] == ways


@pytest.mark.rule("MARKER-FREE-SIDE")
def test_a_turned_symbol_takes_the_side_of_its_own_orientation() -> None:
    plain = box_sym(2)
    body = Box(0, 0, 48, 120)
    turned = replace(plain, views=views_of(body, body, body, plain.pins, ("R0", "R90", "R180")))
    splits = _split_box_pins(turned, 2)
    assert {orient: leg.way for orient, leg in splits[PinRef("A1", "p1")].items()} == {"R0": -1, "R90": -1, "R180": 1}
    assert {orient: leg.way for orient, leg in splits[PinRef("A1", "p2")].items()} == {"R0": 1, "R90": 1, "R180": -1}
