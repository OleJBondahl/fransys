"""Tests for core/outline.py: the padded hull around boxes (layout-0300)."""

import importlib
from dataclasses import replace
from types import SimpleNamespace as Stub
from typing import Any
from unittest.mock import Mock

import pytest
from options_fixtures import core_options

from fransys_layout.core.annex import title_clear
from fransys_layout.core.clearance import Keep, KeepKind, room
from fransys_layout.core.errors import CoreError
from fransys_layout.core.geometry import overlaps
from fransys_layout.core.outline import _runs, framed, outline_hull, outline_keeps, unit_hulls, widened
from fransys_layout.core.outputs import Outline, PagePlacement, Placed, Placements
from fransys_layout.core.sym_values import PinTurn, Sym, Turned
from fransys_layout.core.values import Box, Facts, Finding, Hints, Options, OutlineRoom, PinRef, PlacementProblem, Size

from .conftest import MARKERS
from .cut_fixtures import AREA, elem
from .cycle_fixtures import acyclic_problem
from .pipeline_fixtures import solved_of


def test_one_box_grows_by_margin():
    assert outline_hull([Box(10, 20, 30, 40)], 4) == Box(6, 16, 38, 48)


def test_two_apart_boxes_span_both():
    assert outline_hull([Box(0, 0, 10, 10), Box(20, 30, 5, 5)], 2) == Box(-2, -2, 29, 39)


def test_nested_inner_box_is_ignored():
    assert outline_hull([Box(0, 0, 100, 50), Box(10, 10, 5, 5)], 3) == Box(-3, -3, 106, 56)


def test_touching_boxes_join_without_gap():
    assert outline_hull([Box(0, 0, 10, 10), Box(10, 0, 10, 10)], 0) == Box(0, 0, 20, 10)


def test_zero_size_box_is_a_point():
    assert outline_hull([Box(7, 8, 0, 0)], 2) == Box(5, 6, 4, 4)


def test_margin_zero_is_the_box_itself():
    assert outline_hull([Box(10, 20, 30, 40)], 0) == Box(10, 20, 30, 40)


def test_empty_boxes_raise():
    with pytest.raises(CoreError, match="no boxes"):
        outline_hull([], 4)


def test_negative_margin_raises():
    with pytest.raises(CoreError, match="negative"):
        outline_hull([Box(0, 0, 1, 1)], -1)


def test_hull_takes_each_edge_from_whichever_box_reaches_furthest():
    boxes = [Box(10, 0, 10, 10), Box(0, 5, 5, 20)]
    assert outline_hull(boxes, 1) == Box(-1, -1, 22, 27)


def test_outline_hull_is_on_the_core_surface():
    from fransys_layout import core

    assert core.outline_hull is outline_hull


_AREA = Size(400, 300)


def _placed(sym: str, x: int, y: int, w: int = 30, h: int = 40) -> Placed:
    box = Box(x, y, w, h)
    return Placed(sym, 1, x, y, "R0", box, Box(x, y - 8, w, h + 16), ())  # one line past the frame (R7350)


_ROOM = OutlineRoom(4, Box(2, 2, 48, 8), Size(64, 48))


def _opts(**given: Any) -> Options:
    return core_options(
        marker_boxes=MARKERS,
        label_gap=8,
        parallel_pitch=48,
        flip_turn="R180",
        driver_first=True,
        arrow_sides=("E", "W"),
        **given,
    )


def _frames(
    *syms: Placed,
    members: tuple[str, ...] = ("a", "b"),
    area: Size = _AREA,
    outline: OutlineRoom = _ROOM,
    bands: tuple[tuple[int, int], ...] = (),
    touching: tuple[tuple[PinRef, PinRef], ...] = (),
) -> tuple[tuple[Outline, ...], tuple[Finding, ...]]:
    placement = Placements((PagePlacement(1, syms, (), (), (), bands),))
    facts = Facts(far_ends=(), touching=touching)
    problem = PlacementProblem(area, (), (), facts, Hints(frames=(("u", frozenset(members)),)))
    return unit_hulls(
        placement,
        problem,
        _opts(outline=outline),
    )


def test_a_unit_frame_is_the_hull_of_its_members_rooms():
    frames, found = _frames(_placed("a", 100, 100), _placed("b", 150, 110, 10, 10), _placed("z", 300, 100))
    assert (frames, found) == ((Outline("u", 1, Box(100, 100, 64, 48), 0, Box(102, 102, 48, 8)),), ())


@pytest.mark.rule("UNIT-OUTLINE")
def test_a_non_member_between_two_members_gives_two_frames_and_neither_holds_it():
    """UNIT-OUTLINES (R1106): one frame per run of members, each with the unit label slot; no frame holds a non-member."""
    frames, found = _frames(_placed("a", 100, 100), _placed("z", 200, 100, 10, 10), _placed("b", 300, 100))
    assert (frames, found) == (
        (Outline("u", 1, Box(100, 100, 64, 48), 0, Box(102, 102, 48, 8)), Outline("u", 1, Box(300, 100, 64, 48), 1, Box(302, 102, 48, 8))),
        (),
    )
    assert not any(f.x < o.box.x + o.box.w and o.box.x < f.x + f.w for o in frames for f in [Box(200, 100, 10, 10)])


@pytest.mark.rule("UNIT-OUTLINE")
def test_members_in_two_bands_get_one_frame_per_band_and_no_two_overlap():
    """K1-BOX-SPLIT-ROW: a unit the cut broke over two row bands draws one frame in each band, never one frame over both."""
    syms = (_placed("a", 20, 20), _placed("b", 100, 20), _placed("c", 20, 150), _placed("d", 100, 150))
    frames, found = _frames(*syms, members=("a", "b", "c", "d"), bands=((0, 100), (140, 240)))
    assert ([o.box.y for o in frames], [o.run for o in frames], found) == ([20, 150], [0, 1], ())
    assert not overlaps(frames[0].box, frames[1].box)


def test_a_run_holds_no_member_of_another_run():
    syms = (_placed("a", 100, 150), _placed("z", 100, 100, 30, 30), _placed("b", 200, 100, 30, 90), _placed("c", 300, 150))
    frames, _ = _frames(*syms, members=("a", "b", "c"))
    assert len(frames) == 2
    assert not overlaps(frames[0].box, frames[1].box)


def test_a_run_with_a_footprint_too_close_is_named_and_the_other_run_is_drawn():
    frames, found = _frames(_placed("a", 100, 100), _placed("z", 140, 100, 10, 10), _placed("b", 300, 100))
    assert ([o.box.x for o in frames], [f.code for f in found]) == ([300], ["OUTLINE_NO_ROOM"])


def test_a_frame_that_leaves_the_content_box_is_named_and_no_frame_is_drawn():
    frames, found = _frames(_placed("a", -2, 5), _placed("b", 40, 5))
    assert (frames, [f.code for f in found]) == ((), ["OUTLINE_NO_ROOM"])


def test_the_keeps_of_a_frame_are_its_line_and_label_never_its_inside():
    keeps = outline_keeps([Outline("u", 1, Box(100, 100, 80, 60), 0, Box(102, 102, 48, 8))], _ROOM, 1)
    assert [k.kind for k in keeps] == [KeepKind.OUTLINE] * 5
    assert room(Box(179, 120, 2, 2), keeps) != ()
    assert room(Box(130, 120, 4, 4), keeps) == ()
    assert room(Box(104, 104, 4, 4), keeps) != ()
    assert outline_keeps([Outline("u", 2, Box(100, 100, 80, 60), 0, Box(102, 102, 48, 8))], _ROOM, 1) == ()


def test_a_small_unit_frame_grows_to_the_natural_size_of_its_symbol():
    frames, _ = _frames(_placed("a", 100, 100, 10, 10), _placed("b", 112, 100, 10, 10))
    assert [(o.box.w, o.box.h) for o in frames] == [(64, 48)]


def _sym(sid: str) -> Sym:
    box = Box(-8, 0, 16, 32)
    return Sym(sid, None, {"": Size(16, 8)}, (), (), {"R0": Turned(box, box, box, (), row_footprint=box)}, rank=0)


def test_a_member_symbol_holds_the_margin_and_the_label_room_grown_to_whole_cells():
    held = replace(_sym("a"), views={"R0": replace(_sym("a").views["R0"], bare=_sym("a").views["R0"])})  # a frame's room closes to wires
    problem = PlacementProblem(_AREA, (held, _sym("z")), (), Facts(far_ends=()), Hints(frames=(("u", frozenset({"a"})),)))
    a, z = framed(problem, _opts(outline=_ROOM)).symbols
    assert (a.footprint, a.row_footprint, z.footprint) == (Box(-16, -24, 32, 72), Box(-16, -24, 32, 72), Box(-8, 0, 16, 32))
    assert framed(problem, _opts()) is problem
    for turned in (a.views["R0"], widened(problem, (Finding("OUTLINE_NO_ROOM", "", 1, "u"),), _opts(outline=_ROOM)).symbols[0].views["R0"]):
        assert turned.bare == replace(turned, bare=None)


def test_a_member_drops_past_its_footprint_and_keeps_a_longer_drop():
    views = {"R0": replace(_sym("a").views["R0"], pins=(PinTurn(0, 0, "N"), PinTurn(0, 32, "S")))}
    symbol = replace(_sym("a"), views=views, drop={"S": 40})
    problem = PlacementProblem(_AREA, (symbol,), (), Facts(far_ends=()), Hints(frames=(("u", frozenset({"a"})),)))
    assert framed(problem, _opts(outline=_ROOM)).symbols[0].drop == {"N": 24, "S": 40}


@pytest.mark.rule("UNIT-OUTLINE")
def test_a_framed_device_of_one_pin_columns_beside_a_strip_stands_in_one_row_and_one_frame():
    """K1-BOX-SPLIT-ROW: eight framed columns (880 G) after a five-column strip (750 G) fill no one row together;
    the cut keeps the frame's members in one row, so the device draws one frame. Probe: the old `(whole, block)` cut key."""
    k1 = [elem(f"k{i}", 110) for i in range(1, 9)]
    syms = (*(elem(f"x{i}", 150) for i in range(1, 6)), *k1)
    problem = PlacementProblem(AREA, syms, (), Facts(far_ends=()), Hints(frames=(("K1", frozenset(s.id for s in k1)),)))
    placement = solved_of(problem, _opts(outline=_ROOM, min_fill=0.0)).placement
    assert [o.key for o in placement.outlines] == ["K1"]


def test_a_framed_member_keeps_its_neighbour_outside_the_margin_and_label_room():
    """A symbol attached above a member stands 8 off a bare footprint; the frame needs 10 (R1269). Probe: `framed` skipped in `solve`."""
    problem = replace(acyclic_problem(), hints=Hints(frames=(("u", frozenset({"q"})),)))
    placement = solved_of(problem, _opts(outline=_ROOM)).placement
    assert [o.key for o in placement.outlines] == ["u"]
    assert not any(overlaps(placement.outlines[0].box, p.footprint) for p in placement.pages[0].placed if p.sym != "q")


def test_a_titled_frames_label_keep_and_frame_are_as_wide_as_its_title():
    wide, _ = _frames(_placed("a", 100, 100, 10, 10), members=("a",), outline=replace(_ROOM, titles=(("u", 90),)))
    assert wide[0].box.w == 92
    assert (wide[0].label.x - wide[0].box.x, wide[0].label.w) == (2, 90)
    title = outline_keeps(wide, _ROOM, 1)[-1]
    assert (title.kind, title.box) == (KeepKind.OUTLINE, wide[0].label)


def test_the_title_keep_is_owned_by_the_title_so_a_member_of_the_frame_is_kept_off_it():
    keeps = outline_keeps([Outline("u", 1, Box(100, 100, 120, 60), 0, Box(102, 102, 48, 8))], _ROOM, 1)
    assert [k.owner for k in keeps] == ["u"] * 4 + ["title of u"]


_FRAME = Outline("u", 1, Box(100, 100, 64, 48), 0, Box(102, 102, 48, 8))


def _titled(x: int, *foreign: Box) -> Outline:
    wire = Keep("", Box(x, 80, 0, 40), KeepKind.WIRE, "w")
    return title_clear(_FRAME, (wire,), foreign, (None, 4, 8, ()))


@pytest.mark.rule("UNIT-OUTLINE")
def test_a_title_a_wire_crosses_slides_right_and_the_frame_widens_to_hold_it():
    """A wire enters q at x=880, through its frame's title. Probe: `titled` skipped in `solve`."""
    problem = replace(acyclic_problem(), hints=Hints(frames=(("u", frozenset({"q"})),)))
    (frame,) = solved_of(problem, _opts(outline=_ROOM)).annotations.outlines
    assert (frame.box, frame.label) == (Box(864, 72, 74, 56), Box(888, 74, 48, 8))


@pytest.mark.rule("UNIT-OUTLINE")
def test_a_title_no_wire_crosses_stays_at_the_left():
    assert _titled(160) == _FRAME


@pytest.mark.rule("UNIT-OUTLINE")
def test_a_title_slides_past_a_text_that_stands_where_a_wires_edge_would_put_it():
    wire = Keep("", Box(120, 80, 0, 40), KeepKind.WIRE, "w")
    text = Keep("", Box(128, 100, 8, 16), KeepKind.TEXT, "t")
    moved = title_clear(_FRAME, (wire, text), (), (None, 4, 8, ()))
    assert (moved.box.w, moved.label.x) == (90, 140)


@pytest.mark.rule("UNIT-OUTLINE")
def test_a_slid_title_keeps_the_wire_gap_on_its_left():
    wires = [Keep("", Box(x, 80, 0, 40), KeepKind.WIRE, "w") for x in (120, 140)]
    text = Keep("", Box(128, 100, 8, 16), KeepKind.TEXT, "t")
    assert title_clear(_FRAME, (*wires, text), (), (None, 4, 8, ())).label.x == 144


@pytest.mark.rule("UNIT-OUTLINE")
def test_a_crossed_title_goes_to_the_foot_when_the_frame_has_no_room_to_widen_or_rise():
    frame = replace(_FRAME, box=Box(100, 2, 64, 48), label=Box(102, 4, 48, 8))  # at the content box's top
    wire = Keep("", Box(80, 8, 120, 0), KeepKind.WIRE, "w")
    foreign, on = (Box(170, 2, 10, 10),), (Size(400, 400), 4, 8, ())
    assert title_clear(frame, (wire,), foreign, on) == replace(frame, label=Box(102, 40, 48, 8))  # no widening, no rise
    assert title_clear(replace(frame, mating=1), (wire,), foreign, on) == replace(frame, mating=1)  # no foot under a mating edge
    text = Keep("", Box(100, 40, 40, 8), KeepKind.TEXT, "t")  # at the foot: the bottom edge sinks past it
    sunk = title_clear(frame, (wire, text), foreign, on)
    assert (sunk.box, sunk.label.y) == (Box(100, 2, 64, 60), 52)
    assert title_clear(frame, (wire, text), foreign, (Size(400, 50), 4, 8, ())) == frame  # no spot at the foot either: it stays


@pytest.mark.rule("MATE-TOUCHING")
@pytest.mark.parametrize(("mating", "wire"), [(0, Box(80, 106, 120, 0)), (1, Box(0, 148, 200, 0))])
def test_a_frames_mating_edge_never_moves(mating, wire):
    """A wire along the mating side, or across the title under it, leaves the plug's edge where it stands (R7313)."""
    frame = replace(_FRAME, mating=mating)
    moved = title_clear(frame, (Keep("", wire, KeepKind.WIRE, "w"),), (Box(170, 100, 10, 10),), (Size(400, 400), 4, 8, ()))  # no room sideways
    edge = (moved.box.y, moved.box.y + moved.box.h)[mating]
    assert edge == (frame.box.y, frame.box.y + frame.box.h)[mating]


@pytest.mark.rule("UNIT-OUTLINE")
def test_a_title_in_a_level_wires_row_rises_above_it_with_the_frames_top():
    wire = Keep("", Box(80, 106, 120, 0), KeepKind.WIRE, "w")
    raised = replace(_FRAME, box=Box(100, 92, 64, 56), label=Box(102, 94, 48, 8))
    assert title_clear(_FRAME, (wire,), (Box(170, 100, 10, 10),), (Size(400, 400), 4, 8, ())) == raised


@pytest.mark.rule("UNIT-OUTLINE")
@pytest.mark.parametrize(
    ("mating", "wires", "title_y", "box"),
    [  # under a mating top the free bottom edge sinks; a second wire in the first gap sends the title past it
        (0, (142,), 146, Box(100, 100, 64, 56)),
        (0, (142, 156), 160, Box(100, 100, 64, 70)),
        (None, (106, 91), 79, Box(100, 77, 64, 71)),
    ],
    ids=["free-bottom-edge", "gap-below", "gap-above"],
)
def test_a_title_moved_outward_keeps_the_wire_gap_on_both_sides(mating, wires, title_y, box):
    frame = replace(_FRAME, mating=mating, label=Box(102, 102 if mating is None else 138, 48, 8))
    keeps = [Keep("", Box(80, y, 120, 0), KeepKind.WIRE, "w") for y in wires]
    moved = title_clear(frame, keeps, (Box(170, 100, 10, 10),), (Size(400, 400), 4, 8, ()))  # no room sideways
    assert (moved.label.y, moved.box) == (title_y, box)


@pytest.mark.rule("UNIT-OUTLINE")
def test_a_title_rises_along_a_side_line_it_shares_and_never_through_a_line_above():
    wire = Keep("", Box(80, 106, 84, 0), KeepKind.WIRE, "w")
    beside, above = (
        outline_keeps([Outline("v", 1, b, 0, Box(b.x + 6, b.y + 2, 8, 8))], _ROOM, 1) for b in (Box(164, 100, 64, 48), Box(60, 52, 160, 48))
    )
    foreign, on = (Box(164, 100, 64, 48),), (Size(400, 400), 4, 8, ())
    assert title_clear(_FRAME, (wire, *beside), foreign, on).box == Box(100, 92, 64, 56)
    assert title_clear(_FRAME, (wire, *above), foreign, on) == replace(_FRAME, label=Box(102, 138, 48, 8))  # the foot, not through it


@pytest.mark.rule("UNIT-OUTLINE")
@pytest.mark.parametrize(
    ("wires", "box"),
    [  # a wire along each side, two above, one in a lengthened line, one that only crosses, one on the raised top
        ([Box(0, 100, 200, 0), Box(0, 92, 200, 0)], Box(100, 78, 64, 70)),
        ([Box(0, 148, 200, 0)], Box(100, 100, 64, 56)),
        ([Box(100, 80, 0, 100)], Box(92, 100, 72, 48)),
        ([Box(164, 80, 0, 100), Box(170, 100, 30, 0)], Box(100, 92, 72, 56)),
        ([Box(180, 148, 0, 9), Box(80, 148, 20, 0)], _FRAME.box),
        ([Box(80, 106, 120, 0), Box(152, 92, 12, 0)], Box(100, 84, 64, 64)),
    ],
    ids=["top-twice", "bottom", "left", "lengthened", "crossed", "raised-title"],
)
def test_a_frame_line_a_wire_runs_along_moves_out(wires, box):
    moved = title_clear(_FRAME, [Keep("", w, KeepKind.WIRE, "w") for w in wires], (), (Size(200, 400), 4, 8, ()))
    assert (moved.box, moved.label.y - moved.box.y) == (box, 2)


@pytest.mark.rule("UNIT-OUTLINE")
def test_a_title_a_moved_top_would_lay_on_a_members_text_moves_one_step_further():
    keeps = [Keep("", Box(80, 100, 120, 0), KeepKind.WIRE, "w"), Keep("", Box(120, 94, 8, 4), KeepKind.TEXT, "m")]
    assert title_clear(_FRAME, keeps, (), (Size(200, 400), 4, 8, {"m"})).box == Box(100, 84, 64, 64)


def test_a_member_at_an_x_tie_joins_the_earlier_run_that_holds_no_foreign_box():
    """R1106: the order (x, y) puts a lower member between two upper ones; the upper ones still frame once."""
    top_a, low, top_b = Box(0, 0, 10, 10), Box(0, 40, 10, 10), Box(20, 0, 10, 10)
    wall = Box(0, 20, 40, 10)
    assert _runs([top_a, low, top_b], [wall], [], Box(0, 0, 0, 0)) == [[top_a, top_b], [low]]


@pytest.mark.rule("UNIT-OUTLINE")
@pytest.mark.parametrize(("title", "drawn", "codes"), [(400, ["u"], []), (2000, [], ["OUTLINE_NO_ROOM"])])
def test_a_lone_member_under_a_wider_title_holds_the_frames_room_between_its_neighbours(title, drawn, codes):
    """LONE-FRAME-ROOM (R7119): a frame with no room has its members placed again; one the page cannot hold keeps its finding."""
    syms = tuple(elem(name) for name in ("a", "m", "z"))
    problem = PlacementProblem(AREA, syms, (), Facts(far_ends=()), Hints(frames=(("u", frozenset({"m"})),)))
    placement = solved_of(problem, _opts(outline=replace(_ROOM, titles=(("u", title),)), min_fill=0.0)).placement
    assert ([o.key for o in placement.outlines], [f.code for f in placement.findings if f.code == "OUTLINE_NO_ROOM"]) == (drawn, codes)


@pytest.mark.rule("UNIT-OUTLINE")
@pytest.mark.parametrize(("plugged", "frames"), [("abc", [(100, 130)]), ("ac", [(100, 64), (200, 64), (300, 64)])])
def test_mated_members_share_one_frame_and_no_line_runs_on_an_unmated_one(plugged, frames):
    """R7488: the frame is judged as it is drawn, cut at the mating edge; the room of a member reaches past that edge."""
    step = 50 if plugged == "abc" else 100
    at = {s: 100 + n * step for n, s in enumerate("abc")}
    syms = [Placed(s, 1, x, 100, "R0", Box(x, 100, 30, 40), Box(x, 80, 30, 80), ()) for s, x in at.items()]
    syms += [Placed(f"p{s}", 1, at[s], 60, "R0", Box(at[s], 60, 30, 40), Box(at[s], 52, 30, 56), ()) for s in plugged]
    touching = tuple((PinRef(s, "1"), PinRef(f"p{s}", "1")) for s in plugged)
    found, codes = _frames(*syms, members=("a", "b", "c"), touching=touching)
    assert ([(o.box.x, o.box.w) for o in found], codes) == (frames, ())


@pytest.mark.rule("UNIT-OUTLINE")
@pytest.mark.parametrize(
    ("run", "clears", "grows", "expected"), [("b", 1, 0, (1, "w")), ("b", 9, 0, (2, "w")), (None, 1, 0, (0, "w")), ("b", 1, 1, (0, "wgw"))]
)
def test_a_frame_with_no_room_after_widen_opens_a_shared_row_tighter(monkeypatch, run, clears, grows, expected):
    """R7552: members grow first; then one pair fewer per step, from the first round's problem, at most the pairs'; no shared run, no step."""
    solve: Any = importlib.import_module("fransys_layout.core.solve")
    cut, rnd = Stub(blocks=Stub(blocks=(Stub(run=run),))), Stub(markers=(), missed=(), routes=())
    none, no_room = Stub(findings=()), Stub(findings=(Stub(code="OUTLINE_NO_ROOM"),))
    monkeypatch.setattr(solve, "_first_round", lambda opened, *_: (None, cut, None, rnd, opened.problem))
    monkeypatch.setattr(
        solve, "widen", lambda *a: (cut, none if a[3].tight >= clears or "g" in a[3].unit else no_room, rnd, replace(a[3], unit=a[3].unit + "w"), ())
    )
    monkeypatch.setattr(solve, "widened", lambda p, found, _: replace(p, unit=p.unit + "g") if found and p.unit.count("g") < grows else p)
    monkeypatch.setattr(solve, "opening", lambda problem, *_: Stub(problem=problem))
    monkeypatch.setattr(solve, "annotate", after := Mock(side_effect=LookupError))  # the first step past the rounds
    pairs = tuple((PinRef(a, "1"), PinRef(b, "1")) for a, b in ("ab", "cd"))
    problem = PlacementProblem(AREA, (), (), Facts(far_ends=(), touching=pairs), Hints())
    with pytest.raises(LookupError):
        solve._solve(Stub(problem=problem, flow=None), None, None)
    assert (after.call_args.args[2].tight, after.call_args.args[2].unit) == expected
