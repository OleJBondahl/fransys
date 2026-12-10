"""PageEnv.hangings: one Hanging per drawn thing at a pin, built once per page (layout-0395)."""

from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace

from options_fixtures import core_options

from fransys_layout.core import Facts, PlacementProblem
from fransys_layout.core.cut_drawn import cut_stands, mating_stands, stand_pins
from fransys_layout.core.flow_values import Attach, Fan
from fransys_layout.core.geometry import marker_box, marker_box_at, shift, tagged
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
    found = page_hangings([Ref("n1", kind, ends)], prob, options, (1, frozenset()))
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
        return Ref("n1", kind, ends)

    refs = [
        ref(RefKind.TAG, RefEnd(page, None, pin["n"]), RefEnd(2, None, pin["n"])),
        ref(RefKind.TAG, RefEnd(page, None, pin["n"])),
        ref(RefKind.COPY, RefEnd(page, None, pin["e"])),
        ref(RefKind.STAR, RefEnd(page, None, pin["s"])),
        ref(RefKind.STUB, RefEnd(page, None, pin["w"])),
        ref(RefKind.ARROW, RefEnd(page, None, pin["e"])),
    ]
    prob = PlacementProblem(AREA, (free("H"),), (), facts=Facts(far_ends=()), anchors=(Anchor(pin["n"], POSES),))
    return prob, refs, page_hangings(refs, prob, options, (page, frozenset({"H"})))


def test_every_drawn_thing_has_exactly_one_hanging() -> None:
    prob, _, found = _b2_hangings()
    sides = pin_sides(prob)
    kinds = {"n": ["tag", "tag", "anchor"], "e": ["copy"], "s": ["star"], "w": ["stub"]}
    for (sym, pin, orient), side in sides.items():
        assert [h.kind for h in found.get((sym, pin, orient), ())] == kinds[pin], (pin, orient)
        assert all(h.side == side and h.pin == PinRef(sym, pin) for h in found[(sym, pin, orient)])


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
    syms = [free("t0"), elem("k1", 700, 400), elem("k2", 600, 400), elem("k3", 600, 400)]
    nets = [cut_net("feed", *hub_pins("t0"), "k1.n", "k2.n", "k3.n")]
    prob = PlacementProblem(AREA, tuple(syms), tuple(nets), facts=Facts(far_ends=conductors(nets)))
    cut = cut_of(prob, OPTIONS)
    envs = page_envs(cut, prob, OPTIONS)
    assert len(envs) == 2
    counts = []
    for env in envs:
        ends = [e for r in env.refs if r.kind is not RefKind.ARROW for e in r.ends]
        drawn = sum(e.page == env.plan.page for e in ends)
        found = sum(len(hs) for (_, _, o), hs in env.hangings.items() if o == "R0")
        counts.append((found, drawn))
    assert all(f == d for f, d in counts)
    assert sum(d for _, d in counts) > 0


def test_a_tags_hanging_box_is_the_route_obstacle_box_of_the_marker_standing_there() -> None:
    """layout-0406: one tag box for the hanging and the route obstacle, the one its lines name."""
    wide = {o: Box(b.x, b.y, b.w + 20, b.h + 20) for o, b in MARKER.items()}
    options = replace(OPTIONS, tag_table={**OPTIONS.tag_table, 1: MarkerBoxes(wide, wide)})
    boxes = _kind_boxes(RefKind.TAG, options)
    assert boxes
    for (sym, pin, _), (side, box) in boxes.items():
        end = PinRef(sym, pin)
        stand = abut(tagged(options, 1), side, 0, 0, (end, "tag"))
        tag = Marker("n1", RefKind.TAG, 1, stand.x, stand.y, end, stand.orient, lines=1)
        assert box == marker_box(tag, options, drawn=True)
        assert box == marker_box(tag, options)


def test_a_mixed_pins_hanging_stands_at_a_vertical_sibling_and_stays_at_a_horizontal_one() -> None:
    """R548, R829: `Hanging.pin` is the xy pin; `stand_pins` keeps the sibling's side only where it is vertical."""
    pin = {k: PinRef("H", k) for k in "news"}
    far = {k: PinRef("F", k) for k in "news"}
    refs = [Ref("n1", RefKind.STUB, (RefEnd(1, None, pin["w"]),))]
    prob = PlacementProblem(AREA, (free("H"),), (), facts=Facts(far_ends=()))
    undrawn = [(pin["w"], far["w"])]
    vertical = stand_pins([*undrawn, (pin["w"], far["e"])], ([(pin["w"], far["e"])], (), ()), prob.symbols)
    placed = page_hangings(refs, prob, OPTIONS, (1, frozenset({"H"})), vertical)
    assert {(k[1], h.pin.pin, h.side in "NS") for k, hs in placed.items() for h in hs} == {("n", "n", True)}
    pairs = [(pin[k], far[k]) for k in "nsw"]
    horizontal = stand_pins([*pairs, (pin["w"], far["e"])], (pairs, (), ()), prob.symbols)
    placed = page_hangings(refs, prob, OPTIONS, (1, frozenset({"H"})), horizontal)
    assert {(k[1], h.pin.pin) for k, hs in placed.items() for h in hs} == {("w", "w")}


def test_a_mixed_pin_stands_at_the_first_free_vertical_pin_though_a_horizontal_one_comes_first() -> None:
    """R829: with `n` and `w` drawn, `e` (horizontal) comes before `s` in pin order; the stand takes `s`, not the pin itself."""
    pin = {k: PinRef("H", k) for k in "news"}
    far = {k: PinRef("F", k) for k in "news"}
    prob = PlacementProblem(AREA, (free("H"),), (), facts=Facts(far_ends=()))
    pairs = [(pin["n"], far["n"]), (pin["w"], far["w"])]
    got = stand_pins([*pairs, (pin["w"], far["e"])], (pairs, (), ()), prob.symbols)
    assert got[pin["w"]]["R0"] == pin["s"]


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
        return cut_stands(problem, SimpleNamespace(spec=SimpleNamespace(drawn=(), carried=carried), flow=SimpleNamespace(fans=(fan,))))  # ty: ignore[invalid-argument-type] only the three read fields exist

    assert stands(frozenset()) == {}
    assert stands(frozenset({attach.pin}))[attach.pin]["R0"] == PinRef("H", "s")


def test_a_stub_naming_the_mate_partner_hangs_at_the_pins_mating_port() -> None:
    """`mating_stands` names the port only when the stub's conductor goes to the mate partner; the stub hangs there, any other at the pin."""
    sym = free("H")
    sym = replace(sym, pins=tuple(replace(p, mating="s") if p.id == "w" else p for p in sym.pins))
    mate = PinRef("H", "w")

    def hung(far: PinRef) -> set[str]:
        prob = PlacementProblem(AREA, (sym,), (), facts=Facts(mates=((mate, PinRef("F", "w")),), far_ends=((mate, far),)))
        refs = [Ref("n1", RefKind.STUB, (RefEnd(1, None, mate),))]
        return {h.pin.pin for hs in page_hangings(refs, prob, OPTIONS, (1, frozenset({"H"}))).values() for h in hs}

    assert (hung(PinRef("F", "w")), hung(PinRef("F", "e"))) == ({"s"}, {"w"})


def test_an_off_page_mate_partner_still_stands_the_stub_at_the_mating_port() -> None:
    sym = replace(elem("S"), pins=tuple(replace(p, mating="s") if p.id == "n" else p for p in elem("S").pins))
    here, there = PinRef("S", "n"), PinRef("T", "n")
    facts = Facts(far_ends=((here, there),), mated_out=((here, there),))
    problem = PlacementProblem(AREA, (sym,), (), facts=facts)
    assert mating_stands(problem) == {here: PinRef("S", "s")}
