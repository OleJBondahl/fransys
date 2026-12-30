"""The diagram placer: routes, tabs, cut stubs, markers and labels on hand facts."""

from dataclasses import replace
from itertools import pairwise
from typing import Any

from _factory import folded
from diagram_models import chain, diagram_facts

from electrical_symbols import LIBRARY
from fransys_layout import DiagramLayout
from fransys_layout.engines.diagram.read import fit, read_diagrams
from fransys_layout.engines.diagram.read.fit import place_fitted
from fransys_layout.engines.overview.compose import place_diagram
from fransys_layout.engines.overview.lanes.diagram_frame import build_frame
from fransys_layout.engines.overview.sheet_values import BoxFacts, DiagramFacts, LineFacts
from fransys_layout.engines.overview.sizes import TEXT_LEAD, marker_reach, tab_reach
from fransys_layout.geometry import WIRING_GRID, Direction
from fransys_model.kernel import Id

TH = 8
BARE_MARKER = marker_reach(LIBRARY)


def _id(name: str) -> Id[Any]:
    return Id(kind="item", value=name)


def _box(name: str) -> BoxFacts:
    return BoxFacts(box=_id(name), texts=("t",), text_widths=(40,), dashed=False)


def _line(a: str, b: str, tab_a: int | None = None, tab_b: int | None = None) -> LineFacts:
    cable = Id(kind="item", value=f"w-{a}{b}")
    return LineFacts(
        cable=cable,
        a=_id(a),
        b=_id(b),
        label="l",
        label_width=20,
        tab_a=tab_a,
        tab_b=tab_b,
        tab_a_text=None if tab_a is None else "t",
        tab_b_text=None if tab_b is None else "t",
        marker_w=BARE_MARKER,
    )


def _place(facts: DiagramFacts):
    placed = place_diagram(facts)
    assert placed is not None
    return placed


def _lines(placed):
    return {line.cable.value: line for s in placed.sheets for line in s.lines}


def _star(leaves: int):
    names = [f"l{i}" for i in range(leaves)]
    return diagram_facts([_box("hub"), *(_box(n) for n in names)], [_line("hub", n) for n in names])


def _orthogonal(points) -> bool:
    return all(p.x == q.x or p.y == q.y for p, q in pairwise(points))


@folded
def _cut():
    boxes = [_box(f"b{i}") for i in range(12)]
    lines = [_line(f"b{i}", f"b{i + 1}") for i in range(11)]
    return _place(diagram_facts(boxes, lines, width=600))


def test_a_straight_line_is_two_points_from_a_to_b():
    """Equal end y: no track, two points a to b; kills: a jog on a straight run, a/b swapped."""
    placed = _place(diagram_facts([_box("hub"), _box("a")], [_line("hub", "a")]))
    line = _lines(placed)["w-huba"]
    boxes = {b.box.value: b for b in placed.sheets[0].boxes}
    assert len(line.points) == 2
    assert line.points[0].y == line.points[1].y
    assert line.points[0].x == boxes["hub"].x + boxes["hub"].width
    assert line.points[1].x == boxes["a"].x
    assert (line.a, line.b) == (_id("hub"), _id("a"))


def test_a_reversed_line_runs_from_a_all_the_same():
    """Line a to hub, with hub in the left column: points still start at a; kills: no reverse."""
    placed = _place(diagram_facts([_box("hub"), _box("a")], [_line("a", "hub")]))
    boxes = {b.box.value: b for b in placed.sheets[0].boxes}
    first = _lines(placed)["w-ahub"].points[0]
    assert first.x == boxes["a"].x  # a is the right box; its west edge


def test_a_jogged_line_goes_through_its_track():
    """The bending lines of a fan are orthogonal, on a track x, on the grid; kills: a diagonal."""
    placed = _place(_star(3))
    lines = list(_lines(placed).values())
    bending = [ln for ln in lines if len(ln.points) > 2]
    assert bending
    for line in lines:
        assert _orthogonal(line.points)
        assert all(p.x % WIRING_GRID == p.y % WIRING_GRID == 0 for p in line.points)
        assert all(p != q for p, q in pairwise(line.points))
    for line in bending:
        assert line.points[1].x == line.points[2].x  # the vertical run on its track


def test_crossing_lines_take_distinct_tracks_and_no_vertical_runs_overlap():
    """A fan of four needs two tracks; two vertical runs on one x never overlap in y."""
    placed = _place(_star(4))
    runs = []
    for line in _lines(placed).values():
        for p, q in pairwise(line.points):
            if p.x == q.x and p.y != q.y:
                runs.append((p.x, min(p.y, q.y), max(p.y, q.y)))
    assert len({x for x, _, _ in runs}) >= 2
    for i, (x, lo, hi) in enumerate(runs):
        for x2, lo2, hi2 in runs[i + 1 :]:
            assert x != x2 or hi <= lo2 or hi2 <= lo  # kills: overlapping runs on one track


def test_a_same_column_line_detours_to_the_reserved_track():
    """Line a-b inside column 1 leaves both east edges for track count+1; kills: wrong track."""
    boxes = [_box("hub"), _box("a"), _box("b")]
    facts = diagram_facts(boxes, [_line("hub", "a"), _line("hub", "b"), _line("a", "b")])
    placed = _place(facts)
    line = _lines(placed)["w-ab"]
    by = {b.box.value: b for b in placed.sheets[0].boxes}
    edge = by["a"].x + by["a"].width
    first, *_, last = line.points
    assert first.x == last.x == edge
    assert max(p.x for p in line.points) > edge
    assert len({p.x for p in line.points}) == 2
    frame = build_frame(facts)
    assert frame is not None
    trailing = frame.sheets[0].channels[-1]
    assert max(p.x for p in line.points) == trailing.track_x(trailing.count + 1)
    assert _orthogonal(line.points)


def test_a_tab_moves_the_touch_point_out_and_is_placed_with_its_box():
    """A 20 wide tab at hub: touch at the tab's outer edge, a DiagramTab E; kills: no tab."""
    placed = _place(diagram_facts([_box("hub"), _box("a")], [_line("hub", "a", tab_a=20)]))
    hub = next(b for b in placed.sheets[0].boxes if b.box.value == "hub")
    line = _lines(placed)["w-huba"]
    (tab,) = hub.tabs
    assert line.points[0].x == hub.x + hub.width + tab_reach(20)
    assert (tab.side, tab.text_width, tab.cable) == (Direction.E, 20, line.cable)
    assert tab.y == line.points[0].y
    leaf = next(b for b in placed.sheets[0].boxes if b.box.value == "a")
    assert leaf.tabs == ()  # kills: a tab on the box without one


def test_a_west_tab_is_on_the_west_side():
    placed = _place(diagram_facts([_box("hub"), _box("a")], [_line("hub", "a", tab_b=24)]))
    leaf = next(b for b in placed.sheets[0].boxes if b.box.value == "a")
    assert [(t.side, t.text_width) for t in leaf.tabs] == [(Direction.W, 24)]
    assert _lines(placed)["w-huba"].points[-1].x == leaf.x - tab_reach(24)


def test_a_cut_line_is_a_stub_and_a_marker_on_each_sheet():
    """Each cut line has a half per sheet ending at its marker; kills: a missing half or marker."""
    placed = _cut()
    assert len(placed.sheets) >= 2
    numbers = [s.number for s in placed.sheets]
    assert numbers == list(range(1, len(numbers) + 1))
    cut_cables = {m.cable for s in placed.sheets for m in s.markers}
    assert len(cut_cables) == len(placed.sheets) - 1
    for cable in cut_cables:
        halves = [(s, ln) for s in placed.sheets for ln in s.lines if ln.cable == cable]
        assert len(halves) == 2
        for sheet, line in halves:
            (marker,) = (m for m in sheet.markers if m.cable == cable)
            other = next(s.number for s, _ in halves if s.number != sheet.number)
            assert marker.at_sheet == other
            assert (marker.x, marker.y) == (line.points[-1].x, line.points[-1].y)
            assert len(line.points) == 2


def test_a_cut_stub_ends_inside_its_zone():
    """Left stub ends its marker reach short of the zone's end; the right one at it."""
    placed = _cut()
    first, second = placed.sheets[0], placed.sheets[1]
    (marker,) = (m for m in first.markers)
    (back,) = (m for m in second.markers if m.cable == marker.cable)
    assert back.x == 2 * WIRING_GRID + BARE_MARKER
    assert marker.x % WIRING_GRID == 0
    right = max(b.x + b.width for b in first.boxes)
    assert right < marker.x
    line = next(ln for ln in second.lines if ln.cable == marker.cable)
    assert line.points[0].x > BARE_MARKER  # the half starts at its box, left of its marker


def test_a_label_sits_above_the_longest_horizontal_run():
    """Straight line: label centred over the run, one text lead above it; kills: label below."""
    placed = _place(diagram_facts([_box("hub"), _box("a")], [_line("hub", "a")]))
    line = _lines(placed)["w-huba"]
    p, q = line.points
    assert line.text_x == (p.x + q.x) // 2 // WIRING_GRID * WIRING_GRID
    assert line.text_y <= p.y - TH // 2 - TEXT_LEAD
    assert line.text_y > p.y - 4 * WIRING_GRID  # close to the run


def test_a_diagram_that_does_not_fit_is_none():
    assert place_diagram(diagram_facts([_box("a"), _box("b")], [_line("a", "b")], height=8)) is None


def test_the_same_facts_give_the_same_placement():
    assert _place(_star(3)) == _place(_star(3))


def test_a_cut_chain_is_a_layout_with_matching_markers():
    """DiagramLayout accepts the cut placement: every marker finds its line on its sheet."""
    (facts,) = read_diagrams(chain(12), LIBRARY)
    placed = _place(replace(facts, width=600))
    assert len(placed.sheets) >= 2
    layout = DiagramLayout(diagrams=(placed,), keys=(("k",),) * len(placed.sheets))
    markers = [m for s in layout.diagrams[0].sheets for m in s.markers]
    assert len(markers) == 2 * (len(placed.sheets) - 1)
    for sheet in placed.sheets:
        lines = {(ln.cable, ln.a, ln.b) for ln in sheet.lines}
        assert all((m.cable, m.a, m.b) in lines for m in sheet.markers)


def _far_marker_x(model) -> int:
    (facts,) = read_diagrams(model, LIBRARY)
    placed = place_fitted(model, LIBRARY, facts)
    assert placed is not None
    return placed.sheets[1].markers[0].x


def test_a_wide_marker_text_widens_the_room_of_its_marker(monkeypatch):
    """The far marker stands one measured reach in: the fitted flag's, not a fixed number."""
    model = chain(20)
    short, wide = "p2:3C", "p123:12AB"
    monkeypatch.setattr(fit, "diagram_marker_text", lambda *_: short)
    assert _far_marker_x(model) == 2 * WIRING_GRID + marker_reach(LIBRARY, short) > 2 * WIRING_GRID + BARE_MARKER
    monkeypatch.setattr(fit, "diagram_marker_text", lambda *_: wide)
    assert _far_marker_x(model) == 2 * WIRING_GRID + marker_reach(LIBRARY, wide) > 2 * WIRING_GRID + marker_reach(LIBRARY, short)


def test_the_room_holds_the_widest_text_of_every_document_that_reads_the_sheet(monkeypatch):
    """The second reader's text is the wider one: its page numbers are higher."""
    narrow, wide = "p2:3C", "p123:12AB"
    model = chain(20)
    monkeypatch.setattr(fit, "svg_keys", lambda *_: {"a": "1", "b": "2"})
    monkeypatch.setattr(fit, "diagram_marker_text", lambda _model, document, *_: {"a": narrow, "b": wide}[document])
    assert _far_marker_x(model) == 2 * WIRING_GRID + marker_reach(LIBRARY, wide) > 2 * WIRING_GRID + marker_reach(LIBRARY, narrow)
