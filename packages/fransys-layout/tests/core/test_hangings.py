"""PageEnv.hangings: one Hanging per drawn thing at a pin, built once per page (layout-0395)."""

from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace
from typing import Any

import pytest
from options_fixtures import core_options
from turn_fixtures import marker_views

from fransys_layout.core import Facts, PlacementProblem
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
from .flow_builders import conductors, hub_pins, net, poles
from .pipeline_fixtures import cut_of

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
    """A tag (twice), copy, star, stub and an arrow on page 1, a tag on page 2, one anchor."""
    pin = {k: PinRef("H", k) for k in "nesw"}
    page = 1

    def ref(kind: RefKind, *ends: RefEnd) -> Ref:
        return Ref("n1", kind, ends, 0)

    refs = [
        ref(RefKind.TAG, RefEnd(page, None, pin["n"]), RefEnd(2, None, pin["n"])),
        ref(RefKind.TAG, RefEnd(page, None, pin["n"])),
        ref(RefKind.COPY, RefEnd(page, None, pin["e"])),
        ref(RefKind.STUB, RefEnd(page, None, pin["w"])),
        ref(RefKind.ARROW, RefEnd(page, None, pin["e"])),
    ]
    prob = PlacementProblem(AREA, (free("H"),), (), facts=Facts(far_ends=()), anchors=(Anchor(pin["n"], POSES),))
    return prob, refs, page_hangings(refs, prob, options, (page, frozenset({"H"}), {}, {}))


def test_every_drawn_thing_has_exactly_one_hanging() -> None:
    prob, _, found = _b2_hangings()
    sides = pin_sides(prob)
    kinds = {"n": ["tag", "tag", "anchor"], "e": ["copy"], "s": [], "w": ["stub"]}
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
    syms = [free("t0"), elem("k1", 700, 400), elem("k2", 600, 400), elem("k3", 600, 400), free("z")]
    nets = [cut_net("feed", *hub_pins("t0"), "k1.n", "k2.n", "k3.n"), net("m", "z.e", crosses_unit=True)]
    out = (PinRef("z", "e"), PinRef("out", "e"))  # leaves the unit: a stub that stands at its pin
    prob = PlacementProblem(AREA, tuple(syms), tuple(nets), facts=Facts(far_ends=(*conductors(nets), out)))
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
    vertical = stand_pins([*undrawn, (pin["w"], far["e"])], ([(pin["w"], far["e"])], (), ()), prob.symbols)
    placed = page_hangings(refs, prob, OPTIONS, (1, frozenset({"H"}), vertical, {}))
    assert {(k[1], h.pin.pin, h.side in "NS") for k, hs in placed.items() for h in hs} == {("n", "n", True)}
    pairs = [(pin[k], far[k]) for k in "nsw"]
    horizontal = stand_pins([*pairs, (pin["w"], far["e"])], (pairs, (), ()), prob.symbols)
    placed = page_hangings(refs, prob, OPTIONS, (1, frozenset({"H"}), horizontal, {}))
    assert {(k[1], h.pin.pin) for k, hs in placed.items() for h in hs} == {("w", "w")}


def test_a_mixed_pin_stands_at_the_first_free_vertical_pin_though_a_horizontal_one_comes_first() -> None:
    """R829: with `n` and `w` drawn, `e` (horizontal) comes before `s` in pin order; the stand takes `s`, not the pin itself."""
    pin = {k: PinRef("H", k) for k in "news"}
    far = {k: PinRef("F", k) for k in "news"}
    prob = PlacementProblem(AREA, (free("H"),), (), facts=Facts(far_ends=()))
    pairs = [(pin["n"], far["n"]), (pin["w"], far["w"])]
    got = stand_pins([*pairs, (pin["w"], far["e"])], (pairs, (), ()), prob.symbols)
    assert got[pin["w"]]["R0"] == pin["s"]


def test_stand_pins_takes_the_sibling_sides_as_an_option() -> None:
    """CCO-1: the vertical sibling is the default option value; `sides` names another set and the stand follows it."""
    pin = {k: PinRef("H", k) for k in "news"}
    far = {k: PinRef("F", k) for k in "news"}
    prob = PlacementProblem(AREA, (free("H"),), (), facts=Facts(far_ends=()))
    pairs = [(pin["n"], far["n"]), (pin["w"], far["w"])]
    args = ([*pairs, (pin["w"], far["e"])], (pairs, (), ()), prob.symbols)
    assert stand_pins(*args)[pin["w"]]["R0"] == pin["s"]
    assert stand_pins(*args, sides=frozenset("E"))[pin["w"]]["R0"] == pin["e"]


def test_a_fan_wired_pin_with_a_stub_is_mixed_on_every_symbol_free_sided_or_plain() -> None:
    """R971: a fan-wired pin that stands a stub stands at the free vertical pin, else has none (a ONE-SIDED-PIN leg)."""
    syms = (free("H"), elem("P"))
    attach = {sym: Attach(None, 0, 0, PinRef(sym, "n" if sym == "H" else "s"), net="n1") for sym in ("H", "P")}
    fan = Fan("f", ("n1",), tuple(attach.values()), (), None, 1, "N")
    far = PinRef("F", "x")
    got = stand_pins([(a.pin, far) for a in attach.values()], ((), (fan,), {a.pin for a in attach.values()}), syms)
    assert set(got) == {a.pin for a in attach.values()}
    assert got[attach["H"].pin]["R0"] == PinRef("H", "s")
    assert got[attach["P"].pin] == {"R0": None, "R180": None}
    assert stand_pins([(a.pin, far) for a in attach.values()], ((), (fan,), ()), syms) == {}
    pair = (PinRef("H", "n"), PinRef("G", "y"))
    sibling_fan = Fan("g", ("n2",), (Attach(None, 0, 0, PinRef("H", "s"), net="n2"),), (), None, 1, "N")
    got = stand_pins([pair, (pair[0], far)], ([pair], (sibling_fan,), ()), (free("H"),))
    assert got[pair[0]]["R0"] == PinRef("H", "s")  # a paired mixed pin stands at the sibling the pairs leave free, a fan pin or not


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
    assert split_stand(OPTIONS, "S", (_SPLIT, "stub"), turns=True) == (None, (0, 2 * _GRID))


@pytest.mark.parametrize("lines", [1, 2])
@pytest.mark.rule("MARKER-FREE-SIDE")
def test_a_wire_that_runs_on_sends_the_reference_aside_by_the_fewest_grids_that_clear_its_box(lines: int) -> None:
    options = _split_options(lines)
    corner, stand = split_stand(sized(options, (_SPLIT, "stub"), (), _FAR), "S", (_SPLIT, "stub"), turns=False)
    box = arrow_box(sized(options, (_SPLIT, "stub"), (), _FAR), "S", *stand, (_SPLIT, "stub"))
    assert corner == (stand[0], _GRID)  # sideways, then one grid on
    assert stand[1] == 2 * _GRID
    assert box.x >= 0  # clear of the wire
    assert stand[0] == _GRID or box.x < _GRID  # one grid less would not clear
    assert stand[0] == lines * _GRID  # one line: 1 grid; two lines: 2 grids


@pytest.mark.rule("MARKER-FREE-SIDE")
def test_two_split_pins_16_g_apart_keep_their_references_off_each_others_wire() -> None:
    fit = sized(OPTIONS, (_SPLIT, "stub"), (), _FAR)
    corner, stand = split_stand(fit, "S", (_SPLIT, "stub"), turns=False)
    box = arrow_box(fit, "S", *stand, (_SPLIT, "stub"))
    assert corner is not None
    pins = (0, 16)  # each S pin's wire runs straight down at its x, and each pin has its own one-line reference
    for x, other in ((a, b) for a in pins for b in pins if a != b):
        assert not min(x, x + corner[0]) <= other <= max(x, x + corner[0]), "the leg from the dot to its corner stays off the next pin's line"
        assert not x + box.x < other < x + box.x + box.w, "the box stays off the next pin's line"
    assert box.x + box.w <= pins[1] + box.x, "the two references' boxes do not overlap"


@pytest.mark.parametrize("lines", [1, 2])
@pytest.mark.parametrize("turns", [True, False])
@pytest.mark.rule("MARKER-FREE-SIDE")
def test_the_hung_box_of_a_split_holds_the_box_drawn_at_its_stand(lines: int, *, turns: bool) -> None:
    options, prob = _split_options(lines), PlacementProblem(AREA, (free("H"),), (), facts=Facts(far_ends=()))
    stands = {_SPLIT: {o: None for _, _, o in pin_sides(prob)}}
    end = RefEnd(1, None, _SPLIT, far=_FAR)
    found = page_hangings([Ref("n1", RefKind.STUB, (end,), 0)], prob, options, (1, frozenset(), stands, {_SPLIT: turns}))
    hung = [h for hs in found.values() for h in hs]
    assert hung
    fit = sized(options, (_SPLIT, "stub"), (), _FAR)
    for h in hung:
        box = arrow_box(fit, h.side, *split_stand(fit, h.side, (_SPLIT, "stub"), turns=turns)[1], (_SPLIT, "stub"))
        assert union(h.box_rel, box) == h.box_rel


@pytest.mark.parametrize("tagged_link", [True, False])
@pytest.mark.rule("MARKER-FREE-SIDE")
def test_a_drawn_cross_link_turns_the_wire_of_a_split_pin(*, tagged_link: bool) -> None:
    link = SimpleNamespace(ends=(SimpleNamespace(pin=_SPLIT),), tagged=tagged_link)
    cut: Any = SimpleNamespace(flow=SimpleNamespace(fans=(), columns=(), cross_links=(link,)))
    assert cut_splits({_SPLIT: {"R0": None}}, cut) == {_SPLIT: not tagged_link}
