"""Tests for core/outline.py: the padded hull around boxes (layout-0300)."""

from dataclasses import replace
from typing import Any

import pytest
from options_fixtures import core_options

from fransys_layout.core.annex import title_clear
from fransys_layout.core.clearance import Keep, KeepKind, room
from fransys_layout.core.errors import CoreError
from fransys_layout.core.geometry import overlaps
from fransys_layout.core.outline import _runs, framed, outline_hull, outline_keeps, unit_hulls
from fransys_layout.core.outputs import Outline, PagePlacement, Placed, Placements
from fransys_layout.core.sym_values import Sym, Turned
from fransys_layout.core.values import Box, Facts, Finding, Hints, Options, OutlineRoom, PlacementProblem, Size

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
    return Placed(sym, 1, x, y, "R0", box, box, ())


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
) -> tuple[tuple[Outline, ...], tuple[Finding, ...]]:
    placement = Placements((PagePlacement(1, syms, (), (), (), bands),))
    problem = PlacementProblem(area, (), (), Facts(far_ends=()), Hints(frames=(("u", frozenset(members)),)))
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
    problem = PlacementProblem(_AREA, (_sym("a"), _sym("z")), (), Facts(far_ends=()), Hints(frames=(("u", frozenset({"a"})),)))
    a, z = framed(problem, _opts(outline=_ROOM)).symbols
    assert (a.footprint, a.row_footprint, z.footprint) == (Box(-16, -16, 32, 56), Box(-16, -16, 32, 56), Box(-8, 0, 16, 32))
    assert framed(problem, _opts()) is problem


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
    return title_clear(_FRAME, (wire,), foreign, (None, 4))


@pytest.mark.rule("UNIT-OUTLINE")
def test_a_title_a_wire_crosses_slides_right_and_the_frame_widens_to_hold_it():
    """A wire enters q at x=1032, through its frame's title. Probe: `titled` skipped in `solve`."""
    problem = replace(acyclic_problem(), hints=Hints(frames=(("u", frozenset({"q"})),)))
    (frame,) = solved_of(problem, _opts(outline=_ROOM)).annotations.outlines
    assert (frame.box, frame.label) == (Box(1016, 64, 74, 56), Box(1040, 66, 48, 8))


@pytest.mark.rule("UNIT-OUTLINE")
def test_a_title_no_wire_crosses_stays_at_the_left():
    assert _titled(160) == _FRAME


@pytest.mark.rule("UNIT-OUTLINE")
def test_a_crossed_title_stays_when_the_frame_has_no_room_to_widen_or_rise():
    frame = replace(_FRAME, box=Box(100, 2, 64, 48), label=Box(102, 4, 48, 8))  # at the content box's top
    wire = Keep("", Box(80, 8, 120, 0), KeepKind.WIRE, "w")
    assert title_clear(frame, (wire,), (Box(170, 2, 10, 10),), (Size(400, 400), 4)) == frame


@pytest.mark.rule("UNIT-OUTLINE")
def test_a_title_in_a_level_wires_row_rises_above_it_with_the_frames_top():
    wire = Keep("", Box(80, 106, 120, 0), KeepKind.WIRE, "w")
    raised = replace(_FRAME, box=Box(100, 92, 64, 56), label=Box(102, 94, 48, 8))
    assert title_clear(_FRAME, (wire,), (Box(170, 100, 10, 10),), (Size(400, 400), 4)) == raised


def test_a_member_at_an_x_tie_joins_the_earlier_run_that_holds_no_foreign_box():
    """R1106: the order (x, y) puts a lower member between two upper ones; the upper ones still frame once."""
    top_a, low, top_b = Box(0, 0, 10, 10), Box(0, 40, 10, 10), Box(20, 0, 10, 10)
    wall = Box(0, 20, 40, 10)
    assert _runs([top_a, low, top_b], [wall]) == [[top_a, top_b], [low]]


@pytest.mark.rule("UNIT-OUTLINE")
@pytest.mark.parametrize(("title", "drawn", "codes"), [(400, ["u"], []), (2000, [], ["OUTLINE_NO_ROOM"])])
def test_a_lone_member_under_a_wider_title_holds_the_frames_room_between_its_neighbours(title, drawn, codes):
    """LONE-FRAME-ROOM (R7119): a frame with no room has its members placed again; one the page cannot hold keeps its finding."""
    syms = tuple(elem(name) for name in ("a", "m", "z"))
    problem = PlacementProblem(AREA, syms, (), Facts(far_ends=()), Hints(frames=(("u", frozenset({"m"})),)))
    placement = solved_of(problem, _opts(outline=replace(_ROOM, titles=(("u", title),)), min_fill=0.0)).placement
    assert ([o.key for o in placement.outlines], [f.code for f in placement.findings if f.code == "OUTLINE_NO_ROOM"]) == (drawn, codes)
