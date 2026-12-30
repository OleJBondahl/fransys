"""The diagram frame: box sizes, ends, channels, sheets and cuts on hand facts."""

import dataclasses
import itertools
from typing import Any

from _factory import folded
from diagram_models import diagram_facts, station
lazy import pytest

from electrical_symbols import LIBRARY
from fransys_layout.core import grid_up
from fransys_layout.engines.diagram.read import read_diagrams
from fransys_layout.engines.overview.compose import place_diagram
from fransys_layout.engines.overview.lanes import diagram_channels
from fransys_layout.engines.overview.lanes.diagram_channels import _apart
from fransys_layout.engines.overview.lanes.diagram_frame import build_frame
from fransys_layout.engines.overview.lanes.frame_values import FrameTrack
from fransys_layout.engines.overview.lanes.plan_channel import plan_channel
from fransys_layout.engines.overview.scene import scene_of
from fransys_layout.engines.overview.sheet_values import BoxFacts, DiagramFacts, LineFacts, PlaceRoom, PlaceTitle
from fransys_layout.engines.overview.sizes import (
    attach_pitch,
    label_room,
    marker_reach,
    tab_reach,
)
from fransys_layout.geometry import WIRING_GRID, Direction
from fransys_layout.lint import lint_diagram
from fransys_model.kernel import Id
lazy from fransys_layout.engines.overview.lanes.frame_values import Frame

TH = 8
TRACK_PITCH = 2 * WIRING_GRID  # the house `overview_track_pitch` 2
PAGE_PAD = 2 * WIRING_GRID  # the house `page_pad` 2
BARE_MARKER = marker_reach(LIBRARY)


def _id(name: str) -> Id[Any]:
    return Id(kind="item", value=name)


def _box(name: str, *texts: int) -> BoxFacts:
    return BoxFacts(box=_id(name), texts=("t",) * len(texts or (40,)), text_widths=texts or (40,), dashed=False)


def _line(a: str, b: str, label: int = 20, tab_a: int | None = None, tab_b: int | None = None):
    cable = Id(kind="item", value=f"w-{a}{b}")
    return LineFacts(
        cable=cable,
        a=_id(a),
        b=_id(b),
        label="l",
        label_width=label,
        tab_a=tab_a,
        tab_b=tab_b,
        tab_a_text=None if tab_a is None else "t",
        tab_b_text=None if tab_b is None else "t",
        marker_w=BARE_MARKER,
    )


def _build(facts: DiagramFacts) -> Frame:
    frame = build_frame(facts)
    assert frame is not None
    return frame


def _boxes(frame):
    return {b.box: b for s in frame.sheets for c in s.columns for b in c.boxes}


def _star(leaves: int, **kw):
    names = [f"l{i}" for i in range(leaves)]
    boxes = [_box("hub"), *(_box(n) for n in names)]
    return diagram_facts(boxes, [_line("hub", n) for n in names], **kw)


def test_box_width_fits_the_widest_text_and_the_column_is_uniform():
    """Widths 40 and 100: column 1 holds both, both get the widest; kills: first text."""
    facts = diagram_facts([_box("hub"), _box("a", 40), _box("b", 30, 100)], [_line("hub", "a"), _line("hub", "b")])
    frame = _build(facts)
    boxes = _boxes(frame)
    assert boxes[_id("a")].width == boxes[_id("b")].width == grid_up(100 + 16, WIRING_GRID)
    assert boxes[_id("hub")].width == grid_up(40 + 16, WIRING_GRID)  # kills: one width for all columns


def test_height_fits_the_ends_and_the_texts():
    """Four ends on one side need (4+1) pitches; a three-text box needs its text; kills: no +1."""
    frame = _build(_star(4))
    assert _boxes(frame)[_id("hub")].height == grid_up(5 * attach_pitch(TH), WIRING_GRID)
    tall = diagram_facts([_box("a", 40, 40, 40), _box("b")], [_line("a", "b")])
    assert _boxes(_build(tall))[_id("a")].height == grid_up(3 * TH + 2 * (WIRING_GRID // 2) + 16, WIRING_GRID)


def test_columns_are_centred_on_the_tallest():
    """The hub column is centred on the leaf column; kills: top-aligned columns."""
    frame = _build(_star(3))
    boxes = _boxes(frame)
    leaves = [boxes[_id(f"l{i}")] for i in range(3)]
    hub = boxes[_id("hub")]
    low, high = leaves[0].y, leaves[-1].y + leaves[-1].height
    assert low == PAGE_PAD
    assert hub.y == PAGE_PAD + grid_up(((high - low) - hub.height) // 2, WIRING_GRID)


def test_ends_are_ordered_by_the_far_boxs_top_then_line():
    """Lines hub-c, hub-a, hub-b: the hub's ends run a, b, c (lines 1, 2, 0); kills: line order."""
    boxes = [_box("hub"), _box("a"), _box("b"), _box("c")]
    facts = diagram_facts(boxes, [_line("hub", "c"), _line("hub", "a"), _line("hub", "b")])
    frame = _build(facts)
    hub = _boxes(frame)[_id("hub")]
    assert [e.line for e in hub.ends] == [1, 2, 0]
    assert [e.y for e in hub.ends] == [hub.y + attach_pitch(TH) * k for k in (1, 2, 3)]


def test_the_box_in_the_lower_column_is_left_whatever_the_line_says():
    """Line (leaf, hub) still leaves the hub's east edge and enters the leaf's west edge."""
    facts = diagram_facts([_box("hub"), _box("a"), _box("b")], [_line("a", "hub"), _line("b", "hub")])
    boxes = _boxes(_build(facts))
    assert {e.side for e in boxes[_id("hub")].ends} == {Direction.E}  # kills: left is a
    assert {e.side for e in boxes[_id("a")].ends} == {Direction.W}


def test_a_tab_touches_its_outer_edge_and_widens_the_channel():
    """A 20 wide tab at the hub end: touch x is edge + reach; kills: no tab."""
    plain = _build(diagram_facts([_box("hub"), _box("a")], [_line("hub", "a")]))
    tabbed = _build(diagram_facts([_box("hub"), _box("a")], [_line("hub", "a", tab_a=20)]))
    hub = _boxes(tabbed)[_id("hub")]
    (end,) = hub.ends
    assert hub.touch_x(end) == hub.x + hub.width + tab_reach(20)
    (before,), (after,) = plain.sheets[0].channels[:1], tabbed.sheets[0].channels[:1]
    assert after.tab_l == tab_reach(20)
    assert before.tab_l == 0
    assert after.width - before.width == tab_reach(20)
    west = diagram_facts([_box("hub"), _box("a")], [_line("hub", "a", tab_b=20)])
    leaf = _boxes(_build(west))[_id("a")]
    assert leaf.touch_x(leaf.ends[0]) == leaf.x - tab_reach(20)  # kills: tab on wrong side


def test_the_channel_widens_by_a_track_pitch_per_track():
    """Ends of a fan differ in y, so its cores bend: K is the plan's count and width follows it."""
    for leaves in (2, 3, 4):
        frame = _build(_star(leaves))
        (ch, _last) = frame.sheets[0].channels
        cores = []
        for line in range(leaves):
            (_, _, left), (_, _, right) = frame.ends_of(line)
            cores.append((line, left.y, right.y))
        plan = plan_channel(cores, pitch=TRACK_PITCH)
        assert plan is not None
        assert ch.count == plan.count >= 1  # kills: K ignored
        label = label_room(20)
        assert ch.width == ch.tab_l + label + (ch.count + 1) * TRACK_PITCH + label + ch.tab_r
        assert {t.line for t in ch.tracks} == {c[0] for c in cores if c[1] != c[2]}
    one = _build(_star(1)).sheets[0].channels[0]
    assert one.count == 0  # kills: a straight core takes a track
    assert one.width == label_room(20) * 2 + TRACK_PITCH
    assert one.track_x(1) == one.start + label_room(20) + TRACK_PITCH


def test_a_same_column_line_adds_a_track_pitch_after_the_last_column():
    """Lines hub-a, hub-b, a-b: a-b lies in column 1, gains a pitch; kills: S ignored."""
    boxes = [_box("hub"), _box("a"), _box("b")]
    both = _build(diagram_facts(boxes, [_line("hub", "a"), _line("hub", "b"), _line("a", "b")]))
    none = _build(diagram_facts(boxes, [_line("hub", "a"), _line("hub", "b")]))
    trailing = both.sheets[0].channels[-1]
    assert trailing.same == (2,)
    assert trailing.right is None
    assert trailing.width == label_room(20) + 2 * TRACK_PITCH
    assert none.sheets[0].channels[-1].width == 2 * PAGE_PAD  # nothing routed there
    ends = [e for b in _boxes(both).values() for e in b.ends if e.line == 2]
    assert [e.side for e in ends] == [Direction.E, Direction.E]  # both leave east edges


def test_the_diagram_is_none_when_a_column_is_taller_than_the_sheet():
    assert build_frame(_star(30, height=600)) is None  # kills: no height check
    assert build_frame(_star(3, height=600)) is not None


def test_the_diagram_is_none_when_a_column_is_wider_than_a_sheet():
    assert build_frame(diagram_facts([_box("a", 900), _box("b")], [_line("a", "b")], width=700)) is None


def _path(n: int, width: int):
    boxes = [_box(f"b{i}") for i in range(n)]
    return diagram_facts(boxes, [_line(f"b{i}", f"b{i + 1}") for i in range(n - 1)], width=width)


@folded
def _cut_frames():
    return _build(_path(12, 600)), _build(_path(12, 20000))


def test_columns_fill_a_sheet_until_the_next_one_would_not_fit():
    """The cut falls after the last column that fits; sheets number from 1; kills: early cut."""
    small, big = _cut_frames()
    assert [s.number for s in small.sheets] == list(range(1, len(small.sheets) + 1))
    assert len(small.sheets) >= 2
    assert len(small.cuts) == len(small.sheets) - 1
    first, cut = small.sheets[0], small.cuts[0]
    last = first.columns[-1]
    big_cols = list(big.sheets[0].columns)
    gap = big.sheets[0].channels[last.index].width
    nxt = big_cols[last.index + 1]
    limit = 600 - PAGE_PAD
    assert last.x + last.width + cut.left_zone <= limit
    assert last.x + last.width + gap + nxt.width + cut.left_zone > limit  # kills: cut too early
    assert (cut.left, cut.right, cut.left_sheet) == (last.index, last.index + 1, 1)
    leading_zone = PAGE_PAD + cut.tab_r + label_room(20) + BARE_MARKER
    assert small.sheets[1].columns[0].x == leading_zone
    assert small.sheets[0].columns[0].x == PAGE_PAD
    assert small.sheets[0].channels[-1].left != last.index  # no channel drawn at a cut


def test_a_cut_keeps_every_line_end_on_its_own_sheet():
    small, _ = _cut_frames()
    cut = small.cuts[0]
    (line,) = cut.lines
    sheets = [number for number, _box_, _end in small.ends_of(line)]
    assert sheets == [1, 2]


def test_the_station_frame_is_five_boxes_in_two_columns_all_on_the_grid():
    (facts,) = read_diagrams(station(), LIBRARY)
    frame = _build(facts)
    (sheet,) = frame.sheets
    first, second = sheet.columns
    assert (len(first.boxes), len(second.boxes)) == (1, 4)
    assert frame.cuts == ()
    numbers = []
    for column in sheet.columns:
        numbers += [column.x, column.width]
        for box in column.boxes:
            numbers += [box.x, box.y, box.width, box.height]
            numbers += [e.y for e in box.ends] + [box.touch_x(e) for e in box.ends]
    for ch in sheet.channels:
        numbers += [ch.start, ch.width, ch.tab_l, ch.tab_r, ch.label]
        numbers += [ch.track_x(t) for t in range(1, ch.count + 1)]
    assert all(n % WIRING_GRID == 0 for n in numbers)  # kills: an off-grid size


def test_the_same_facts_give_the_same_frame():
    (facts,) = read_diagrams(station(), LIBRARY)
    assert _build(facts) == _build(facts)


def test_a_flat_column_box_grows_to_hold_its_ends_a_text_apart() -> None:
    """Text 11 G high, five ends on one edge: the flat 27 G row grows, ends sit 11 G apart."""
    boxes = [_box("a")] + [_box(f"b{k}") for k in range(5)]
    lines = [_line("a", f"b{k}") for k in range(5)]
    facts = dataclasses.replace(
        diagram_facts(boxes, lines),
        text_height=11,
        column=tuple(_id(n) for n in ("a", *(f"b{k}" for k in range(5)))),
        row_height=grid_up(11 + 2 * WIRING_GRID, WIRING_GRID),
    )
    frame = _build(facts)
    box = _boxes(frame)[_id("a")]
    ys = sorted(e.y for e in box.ends if e.side == Direction.E)
    assert box.height >= (5 + 1) * 16  # grid_up(11, WIRING_GRID) is 16 on the 8 G grid
    assert {b - a for a, b in itertools.pairwise(ys)} == {16}


def _run(line: int, left_y: int, right_y: int, track: int) -> FrameTrack:
    return FrameTrack(line=line, part=0, left_y=left_y, right_y=right_y, track=track)


def test_a_run_a_left_stretch_lies_along_moves_beyond_it() -> None:
    """Line 0 runs out at y 160 to track 2; line 1 comes in at 160 from track 1."""
    runs = (_run(0, 160, 136, 2), _run(1, 232, 160, 1))
    moved = _apart(runs, frozenset(), 5)
    assert [t.track for t in moved] == [2, 5]


def test_a_run_ending_at_a_same_column_stub_y_moves_beyond_the_stubs() -> None:
    runs = (_run(0, 232, 136, 1), _run(1, 104, 64, 2))
    moved = _apart(runs, frozenset({136}), 5)
    assert [t.track for t in moved] == [5, 2]


def test_runs_that_meet_only_where_they_cross_stay_on_their_tracks() -> None:
    runs = (_run(0, 160, 136, 1), _run(1, 232, 104, 2))
    assert _apart(runs, frozenset(), 5) == runs


def test_a_long_channel_asks_each_run_once(monkeypatch: pytest.MonkeyPatch) -> None:
    asked, real = [], diagram_channels._struck
    monkeypatch.setattr(diagram_channels, "_struck", lambda *a: asked.append(1) or real(*a))
    _apart(tuple(_run(i, i, i + 1, i) for i in range(50)), frozenset({50}), 50)
    assert len(asked) == 50


def test_a_column_one_box_taller_than_the_sheet_continues_on_the_next_sheet() -> None:
    """BLOCK-DIAGRAM-CUT: the moved box starts sheet 2; its hub line is a jump with a marker on each sheet and passes through no box."""
    boxes = [_box("h"), *(_box(f"l{k}") for k in range(5))]
    lines = [_line("h", f"l{k}") for k in range(5)]
    column = max(_build(diagram_facts(boxes, lines)).sheets[0].columns, key=lambda c: len(c.boxes))
    total = column.boxes[-1].y + column.boxes[-1].height - column.boxes[0].y
    facts = diagram_facts(boxes, lines, height=total + 2 * PAGE_PAD - 1)
    frame = _build(facts)
    assert [len(s.columns) for s in frame.sheets] == [2, 1]
    assert len(frame.jumps) == 1
    placed = place_diagram(facts)
    assert placed is not None
    assert [[m.at_sheet for m in s.markers] for s in placed.sheets] == [[2], [1]]
    codes = {f.code for s in placed.sheets for f in lint_diagram(scene_of(facts, s))}
    assert "DIAGRAM_LINE_THROUGH_BOX" not in codes


def test_a_lane_with_no_room_becomes_a_marker_pair() -> None:
    """The sheet ends just under the lowest box: the line that skips a column is a pair of markers (R7419 item 5).

    Probe: the sheet too low for a lane gives no diagram.
    """
    places = [_id(name) for name in ("p", "q", "r")]
    boxes = [dataclasses.replace(_box(name), places=(place,)) for name, place in zip(("hub", "a", "b"), places, strict=True)]
    framed = dataclasses.replace(
        diagram_facts(boxes, [_line("hub", "a"), _line("a", "b"), _line("hub", "b")]),
        frames=tuple(PlaceTitle(frame=place, text="+P", width=20) for place in places),
        room=PlaceRoom(margin=16, title_x=8, title_y=8, title_height=16, least_width=16, least_height=16),
    )
    (lane,) = _build(framed).lanes
    low = dataclasses.replace(framed, height=lane.y + framed.page_pad - WIRING_GRID)
    placed = place_diagram(low)
    assert placed is not None
    assert [(m.cable.value, m.at_sheet) for s in placed.sheets for m in s.markers] == [("w-hubb", 1)] * 2
    assert not [f.code for s in placed.sheets for f in lint_diagram(scene_of(low, s))]


def test_the_row_gap_and_track_pitch_come_from_the_facts() -> None:
    """The gap between a column's boxes and the pitch between a channel's tracks are the facts' own.

    Probe: `row_gap` or `track_pitch` replaced by a constant in the placer.
    """
    facts = _star(3)
    wide = _build(dataclasses.replace(facts, row_gap=facts.row_gap + WIRING_GRID, track_pitch=facts.track_pitch + WIRING_GRID))
    base = _build(facts)

    def column(frame):
        last = max(c.x for s in frame.sheets for c in s.columns)
        return sorted(b.y for b in _boxes(frame).values() if b.x == last)

    assert column(wide)[1] - column(wide)[0] == column(base)[1] - column(base)[0] + WIRING_GRID
    assert wide.sheets[0].channels[0].pitch == base.sheets[0].channels[0].pitch + WIRING_GRID


def test_the_page_pad_comes_from_the_facts() -> None:
    """The first column stands one page pad from the frame line, the facts' own.

    Probe: `page_pad` replaced by a constant in the placer.
    """
    facts = _star(3)
    wide = _build(dataclasses.replace(facts, page_pad=facts.page_pad + WIRING_GRID))
    assert wide.sheets[0].columns[0].x == PAGE_PAD + WIRING_GRID


def test_no_track_runs_through_a_cut_marker() -> None:  # R7419 add.6: a cut with jump stubs, a same-column line and a crossing line
    lines = [_line("h", n) for n in "abcd"] + [_line("a", "g"), _line("a", "c"), _line("b", "d")]
    placed = place_diagram(diagram_facts([_box(n) for n in "habcdg"], lines, height=319))
    assert placed is not None
    runs = [(s, a.x, sorted((a.y, b.y))) for s in placed.sheets for ln in s.lines for a, b in itertools.pairwise(ln.points) if a.x == b.x]
    marks = [(s, m.x, m.x + (BARE_MARKER if m.facing is Direction.E else -BARE_MARKER), m.y) for s in placed.sheets for m in s.markers]
    assert not [x for s, m, far, y in marks for t, x, (low, high) in runs if t is s and min(m, far) < x < max(m, far) and low <= y <= high]
