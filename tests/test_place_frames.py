"""Place frames on the block diagram: the frame rule over the class of nestings (R7419)."""

from dataclasses import replace
from itertools import combinations, pairwise

import fransys as fr
import fransys_parts
import pytest
from fransys_author.design import Design

from electrical_symbols import LIBRARY
from fransys_layout import lay_out_diagrams
from fransys_layout.engines.diagram.read import read_diagrams
from fransys_layout.engines.overview.sizes import marker_reach
from fransys_layout.geometry import Direction
from fransys_model.derive import box_place_chain
from fransys_model.derive.block_diagram import box_lines, box_places, diagram_lines

_DENSE_LINKS = (("K00", "K20"), ("K03", "K30"), ("K14", "K34"), ("K05", "K25"), ("K10", "K33"), ("K06", "K36"), ("K00", "K10"), ("K20", "K30"))


def _design(boxes, cables, places):
    """A model of devices `{tag: place}` joined by `cables`; `places` is `{name: outer name or None}`."""
    d = fr.design("demo_parts")
    d.project(title="Plant", number="P-1", customer="Demo Co", author="d", revision=1)
    d.revision(1, date="2026-01-01", text="first", created="AB")
    made = {}
    for name, outer in places.items():
        made[name] = d.location(name, f"{name} room", within=outer)
    devices = {tag: d.device(tag, "DEMO-CONN-4P", location=made[place] if place else ...) for tag, place in boxes.items()}
    used = dict.fromkeys(boxes, 0)
    for n, (a, b) in enumerate(cables, 1):
        pins = []
        for tag in (a, b):
            pins.append(devices[tag].x1[1 + used[tag] % 4])
            used[tag] += 1
        d.cable(f"W{n}", "DEMO-CBL-4G1.5", length_m=2).core(1, *pins)
    return fr.build(d).model


def _dense(names=("A", "B", "C", "D")):
    boxes = {f"K{p}{i}": names[p] for p in range(4) for i in range(8 if p < 2 else 7)}
    cables = [(f"K{p}{(i - 1) // 2}", f"K{p}{i}") for p in range(4) for i in range(1, 8 if p < 2 else 7)]
    return _design(boxes, [*cables, *_DENSE_LINKS], dict.fromkeys(names))


# name: (boxes, cables, places, frames on the sheets)
_CASES = {
    "two": ({"K1": "E", "K2": "E", "H1": "B"}, [("K1", "K2"), ("K2", "H1")], {"E": None, "B": None}, 2),
    "nested": (
        {"K1": "C", "K2": "C", "M1": "E", "H1": "B", "X9": None},
        [("K1", "K2"), ("K1", "M1"), ("M1", "H1"), ("X9", "H1")],
        {"E": None, "C": "E", "B": None},
        3,
    ),
    "deep": (
        {"S1": "P", "S2": "P", "K1": "Q", "Q1": "M", "M1": "E", "H1": "B", "H2": "B"},
        [("S1", "K1"), ("S2", "K1"), ("K1", "Q1"), ("Q1", "M1"), ("S1", "H1"), ("H1", "H2"), ("S1", "S2")],
        {"E": None, "M": "E", "P": "M", "Q": "M", "B": None},
        5,
    ),
    "one place": ({"K1": "E", "K2": "E"}, [("K1", "K2")], {"E": None}, 0),
    "no place": ({"K1": None, "K2": None}, [("K1", "K2")], {}, 0),
}


def _inside(rect, x, y, w=0, h=0):
    return rect.x <= x and rect.y <= y and x + w <= rect.x + rect.width and y + h <= rect.y + rect.height


def _apart(a, b):
    return a.x + a.width <= b.x or b.x + b.width <= a.x or a.y + a.height <= b.y or b.y + b.height <= a.y


def _runs_on(start, stop, frame):
    """Whether the segment runs along one of the frame's edges."""
    axis, across = ("y", "x") if start.y == stop.y else ("x", "y")
    low, high = sorted((getattr(start, across), getattr(stop, across)))
    size = {"x": frame.width, "y": frame.height}
    return getattr(start, axis) in (getattr(frame, axis), getattr(frame, axis) + size[axis]) and (
        max(low, getattr(frame, across)) < min(high, getattr(frame, across) + size[across])
    )


def _through_title(start, stop, f):
    return (
        min(start.x, stop.x) < f.title_x + f.title_width
        and f.title_x < max(start.x, stop.x) + 1
        and min(start.y, stop.y) < f.title_y + f.title_height
        and f.title_y < max(start.y, stop.y) + 1
    )


def _faults(model, sheet):
    """What breaks the frame rule on one sheet."""
    wide = {ln.cable: ln.label_width for facts in read_diagrams(model, LIBRARY) for ln in facts.lines}
    ends = {(m.x, m.y) for m in sheet.markers}
    stubs = [(ln.text_x, ln.text_y, wide[ln.cable] // 2, ln.cable) for ln in sheet.lines if (ln.points[-1].x, ln.points[-1].y) in ends]
    found = []
    for f in sheet.frames:
        found += [("label", f.title, c) for x, y, h, c in stubs if min(abs(x - f.x), abs(x - f.x - f.width)) <= h and 0 <= y - f.y <= f.height]
        for box in sheet.boxes:
            member = f.frame in box_place_chain(model, box.box)
            if member != _inside(f, box.x, box.y, box.width, box.height) or (not member and not _apart(f, box)):
                found.append(("member", f.title, box.box))
        for line in sheet.lines:
            for start, stop in pairwise(line.points):
                found += [("edge", f.title, line.cable)] if _runs_on(start, stop, f) else []
                found += [("title", f.title, line.cable)] if _through_title(start, stop, f) else []
    for a, b in combinations(sheet.frames, 2):
        if not (_apart(a, b) or _inside(a, b.x, b.y, b.width, b.height) or _inside(b, a.x, a.y, a.width, a.height)):
            found.append(("overlap", a.title, b.title))
    return found


def _sheets(model):
    layout, findings = lay_out_diagrams(model, LIBRARY)
    assert not [f.code for f in findings if f.code.startswith("DIAGRAM")]
    return [sheet for diagram in layout.diagrams for sheet in diagram.sheets]


@pytest.mark.rule("FRAME")
@pytest.mark.parametrize("name", _CASES)
def test_frames_hold_their_members_only_and_no_line_runs_on_them(name):
    boxes, cables, places, frames = _CASES[name]
    model = _design(boxes, cables, places)
    sheets = _sheets(model)
    assert sum(len(s.frames) for s in sheets) == frames
    assert not [fault for sheet in sheets for fault in _faults(model, sheet)]


@pytest.mark.rule("FRAME")
@pytest.mark.parametrize("names", [("A", "B", "C", "D"), ("AA", "BB", "CC", "DD")], ids=["short", "named"])
def test_frames_hold_on_every_sheet_of_a_cut_diagram(names):
    model = _dense(names)
    sheets = _sheets(model)
    assert len(sheets) > 1
    assert all(sheet.frames for sheet in sheets)
    assert not [fault for sheet in sheets for fault in _faults(model, sheet)]


def test_inside_a_frame_a_tag_and_a_title_leave_out_the_frames_location():
    one = _sheets(_design(*_CASES["one place"][:3]))  # no frame: each box keeps its whole tag
    assert sorted(box.texts[0] for sheet in one for box in sheet.boxes) == ["+E-K1", "+E-K2"]
    boxes, cables, places, _ = _CASES["nested"]
    (sheet,) = _sheets(_design(boxes, cables, places))
    assert sorted(box.texts[0] for box in sheet.boxes) == ["-H1", "-K1", "-K2", "-M1", "-X9"]
    assert sorted(f.title for f in sheet.frames) == ["+B B room", "+C C room", "+E E room"]


def test_a_framed_unit_box_leaves_out_its_location():
    parts = fransys_parts.load("demo_parts")
    d = Design(parts)
    d.project(title="Plant", number="P-1", customer="Demo Co", author="d", revision=1)
    d.revision(1, date="2026-01-01", text="first", created="AB")
    u = d.scope("p").unit("demo-unit", revision=1, interface="1", tag="U1")
    u.revision(1, date="2026-01-01", text="first", created="AB")
    inner = u.item("DEMO-CONN-4P", designation="K1", at=d.location("E", "E room"), group=u.group("G", "G"))
    u.boundary(inner.fn("x1"))
    outer = d.item("DEMO-CONN-4P", designation="H1", at=d.location("B", "B room"), group=d.group("H", "H"))
    d.cable("DEMO-CBL-4G1.5", designation="W1").core(1, inner[1], outer[1])
    model = fr.build(parts, d.draft()).model
    (unit,) = (end for line in diagram_lines(model, None) for end in (line.a, line.b) if end.kind == "unit")
    assert [box_lines(model, unit, None, framed=framed)[0] for framed in (False, True)] == ["+E-U1", "-U1"]


def test_no_wire_runs_through_a_page_marker_and_no_box_lies_under_one():
    (facts,) = read_diagrams(model := _dense(), LIBRARY)
    for sheet in _sheets(model):
        for m in sheet.markers:
            wide = max(marker_reach(LIBRARY, text) for text in m.texts)
            low = m.x if m.facing is Direction.E else m.x - wide
            assert facts.page_pad <= low <= facts.width - facts.page_pad - wide
            runs = [run for line in sheet.lines for run in pairwise(line.points) if run[0].x == run[1].x]
            assert not [a for a, b in runs if low < a.x < low + wide and min(a.y, b.y) <= m.y <= max(a.y, b.y)]
            assert not [b for b in sheet.boxes if b.x < low + wide and low < b.x + b.width and b.y <= m.y <= b.y + b.height]


def test_the_frame_check_can_fail():
    boxes, cables, places, _ = _CASES["two"]
    model = _design(boxes, cables, places)
    sheet = _sheets(model)[0]
    first, second = sheet.frames
    stretched = replace(sheet, frames=(replace(first, width=second.x + 16 - first.x), second))
    assert {kind for kind, *_ in _faults(model, stretched)} >= {"member", "overlap"}
    at = sheet.lines[0].points[0]
    on_line = replace(sheet, frames=(replace(first, y=at.y, title_x=at.x, title_y=at.y - 1), second))
    assert {"edge", "title"} <= {kind for kind, *_ in _faults(model, on_line)}


@pytest.mark.parametrize(
    ("chains", "own", "expected"),
    [
        ({"a": ("top", "cab", "door"), "b": ("top", "cab")}, ("top", "cab"), {"a": ("door",), "b": ()}),
        ({"a": ("top", "x"), "b": ("top", "y")}, (), {"a": ("x",), "b": ("y",)}),
        ({"a": ("x",), "b": ()}, (), {"a": ("x",), "b": ()}),
    ],
    ids=["a unit reading", "a place all share", "a box with no place"],
)
def test_the_places_of_a_diagram(chains, own, expected):
    assert box_places(chains, own) == expected
