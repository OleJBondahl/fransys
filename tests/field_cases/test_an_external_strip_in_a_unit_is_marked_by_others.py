"""Field case: a strip supplied by others is marked "by others" in the unit's own schematic, block and cable drawings.
The bug: only the system document marked an external item, so the cabinet drawings showed the customer's strip as ours.
Fixed by the OUTLINES rule BO1 to BO4: an outline per run and one "by others" note per item and page."""

import tempfile
from itertools import pairwise
from pathlib import Path
from typing import Any, NamedTuple

import fransys as fr
from _drawn_facts import symbol_boxes
from _drawn_pages import drawn_pages
from _factory import folded
from _field_designs import fc_design
from _model_build_cover import CABINET_PAGES, SYSTEM_PAGES

from electrical_symbols import LIBRARY
from fransys_layout import lay_out_cables
from fransys_layout.core.geometry import overlaps, shift
from fransys_layout.core.values import Box
from fransys_model.derive.tag_text import external_note


class _Open(NamedTuple):
    pass


@fr.unit("demo-ext", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _ext(u: Any) -> _Open:
    k1 = u.device("K1", "DEMO-RLY-2CO-24")
    k2 = u.device("K2", "DEMO-RLY-2CO-24")
    x90 = u.terminal_strip("X90", None, 3, external=True)
    fr.series(x90[1].outer, k1.coil.A1, wire=("WH", 0.5))
    cable = u.cable("W1", "DEMO-CBL-4G1.5", length_m=2)
    cable.core(1, x90[2].outer, k1.coil.A2)
    cable.core(2, x90[3].outer, k2.coil.A1)
    zero = u.terminal_strip("X91", "DEMO-TB-2.5", 1, rail=fr.M)
    rail = u.terminal_strip("X92", "DEMO-TB-2.5", 1)
    u.dc_supply("PS1", plus=rail[1], minus=zero[1], voltage=24)
    fr.series(k2.coil.A2, zero[1].outer, wire=("BU", 0.5))
    return _Open()


@folded
def _built() -> fr.BuildResult:
    """Built in the tests' bodies, so a build error is a test FAILURE, not a fixture error."""
    root = Path(tempfile.mkdtemp())
    (root / "cover.md").write_text("# Cabinet\n", encoding="utf-8")
    (root / "looms.md").write_text("# Looms\n", encoding="utf-8")
    d = fc_design("Demo plant", customer="Demo Co", author="d", date="2026-01-01", text="first", created="AB")
    cab = d.location("CAB", "Cabinet")
    d.add(_ext, "U1", location=cab)
    schematic = fr.document(
        "demo-ext",
        "demo-ext",
        pages=CABINET_PAGES,
        cover=root / "cover.md",
    )
    looms = fr.document("system", None, pages=SYSTEM_PAGES, cover=root / "looms.md")
    return fr.build(d, schematic, looms)


def _outline_boxes() -> list[tuple[Any, Box]]:
    """Each external outline as (page, the box around its points)."""
    return [(page, _around(o.points)) for page, drawing in drawn_pages(_built().model).items() for o in drawing.outlines]


def _around(points: Any) -> Box:
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return Box(x=min(xs), y=min(ys), w=max(xs) - min(xs), h=max(ys) - min(ys))


def _symbols() -> list[tuple[Any, Any]]:
    """Every symbol the core path draws, as (page, symbol); the strip's are the terminals."""
    return [(page, s) for page, drawing in drawn_pages(_built().model).items() for s in drawing.symbols if s.kind != "wire-marking"]


def test_the_strips_terminals_stand_in_outlines_with_one_note() -> None:
    """Each terminal is inside an outline, no other symbol is, and the frame carries no note (R2127)."""
    outlines = _outline_boxes()
    assert outlines

    def inside(page: Any, s: Any) -> bool:
        return any(p == page and o.x <= s.x <= o.x + o.w and o.y <= s.y <= o.y + o.h for p, o in outlines)

    assert [s.key == "terminal" for page, s in _symbols() if inside(page, s)] == [True] * 3
    notes = [
        t.text
        for drawing in drawn_pages(_built().model).values()
        for t in (*drawing.texts, *(o.label for o in drawing.outlines if o.label))
        if t.text == external_note()
    ]
    assert notes == []


def test_the_cable_end_box_of_the_strip_is_not_marked_by_others() -> None:
    """In the unit's own cable block no end box, the strip's `X90` included, says by others."""
    laid = lay_out_cables(_built().model, LIBRARY)[0]
    labels = [e.label for b in laid.blocks.values() if b.unit is not None for e in b.ends]
    assert any("X90" in label for label in labels)
    assert not any(external_note() in label for label in labels)


def _body(s: Any) -> Box:
    """The body box of a drawn symbol, on the page."""

    return shift(symbol_boxes(s.key, poles=s.poles, orient=s.orient)[0], s.x, s.y)


def test_no_outline_box_holds_a_foreign_symbol() -> None:
    """BO6: the strip's terminals stand in two chain columns; a run is cut where K2 falls inside."""
    foreign = [(page, _body(s)) for page, s in _symbols() if s.key != "terminal"]
    assert foreign
    assert _outline_boxes(), "no outline on the core Drawing: the check would pass over nothing"
    assert [(p, q) for p, o in _outline_boxes() for r, q in foreign if p == r and overlaps(o, q)] == []


def _edges(box: Box) -> list[tuple[int, int, int, int]]:
    """A box's four edges as segments (x1, y1, x2, y2)."""
    right, bottom = box.x + box.w, box.y + box.h
    return [
        (box.x, box.y, right, box.y),
        (box.x, bottom, right, bottom),
        (box.x, box.y, box.x, bottom),
        (right, box.y, right, bottom),
    ]


def _lies_on(one: tuple[int, int, int, int], two: tuple[int, int, int, int]) -> bool:
    """Whether two orthogonal segments share a line and a stretch of positive length."""
    (ax, ay, bx, by), (cx, cy, dx, dy) = one, two
    if ax == bx == cx == dx:
        return min(max(ay, by), max(cy, dy)) > max(min(ay, by), min(cy, dy))
    if ay == by == cy == dy:
        return min(max(ax, bx), max(cx, dx)) > max(min(ax, bx), min(cx, dx))
    return False


def _segments(lines: list[tuple[Any, Any]]) -> list[tuple[Any, tuple[int, int, int, int]]]:
    """Each polyline's segments (x1, y1, x2, y2), by page."""
    return [(page, (*a, *b)) for page, points in lines for a, b in pairwise(points)]


def _lines(*, cable: bool) -> list[tuple[Any, tuple[int, int, int, int]]]:
    """The segments of the drawn wires by page: the cable styles, or the plain wires."""
    return _segments(
        [(page, w.points) for page, drawing in drawn_pages(_built().model).items() for w in drawing.wires if (w.style != "wire") is cable]
    )


def test_no_outline_edge_lies_on_a_wire_or_a_symbol_body_edge() -> None:
    """BO6-SHRINK: an outline edge never lies on a wire, nor on a symbol body's edge.

    -X90:1's tag ends at 188 and the gap puts its edge at 192, where W1's trunk ran; the routers
    now refuse a run along an outline by others, so the trunk moves off it.
    """
    bodies = [(page, _body(s)) for page, s in _symbols() if s.key != "terminal"]
    bodies += [(page, _body(s)) for page, s in _symbols() if s.key == "terminal"]
    marks = _lines(cable=False) + _lines(cable=True) + [(page, edge) for page, box in bodies for edge in _edges(box)]
    edges = [(p, e) for p, o in _outline_boxes() for e in _edges(o)]
    assert edges
    assert [(e, s) for p, e in edges for q, s in marks if p == q and _lies_on(e, s)] == []


# BO6-SHRINK ratchet: harness lines drawn at tier 2 (along an outline by others); may only fall
_TIER_TWO_LINES = 0


def test_the_lines_along_an_outline_by_others_only_fall() -> None:
    """BO6-SHRINK: a line runs along an outline only where tier 1 found no path; ratchet, never up.

    Measured 0 over every field case's build (2026-10-14).
    """
    sides = [(p, e) for p, o in _outline_boxes() for e in _edges(o)]
    along = [(page, segment) for page, segment in _lines(cable=True) if any(p == page and _lies_on(segment, e) for p, e in sides)]
    assert len(along) <= _TIER_TWO_LINES


def test_every_external_outline_run_is_the_by_others_frame_with_its_label() -> None:
    """BY-OTHERS-P3 (R1256 O2 (c)): each run of the strip's frame is the `unit-outline-by-others` symbol with no corner text (R2127)."""
    outlines = [o for drawing in drawn_pages(_built().model).values() for o in drawing.outlines]
    assert outlines
    assert {o.key for o in outlines} == {"unit-outline-by-others"}
    assert [o.label for o in outlines] == [None] * len(outlines)


def _cuts(box: Any, a: tuple[int, int], b: tuple[int, int], m: int = 0) -> bool:
    (x1, y1), (x2, y2) = a, b
    if x1 == x2:
        return bool(box.x - m < x1 < box.x + box.w + m and min(y1, y2) < box.y + box.h + m and max(y1, y2) > box.y - m)
    return bool(box.y - m < y1 < box.y + box.h + m and min(x1, x2) < box.x + box.w + m and max(x1, x2) > box.x - m)


def test_no_frame_edge_passes_through_a_text() -> None:
    """TEXT-KEEPS A1: a framed terminal's tag stands wholly inside or wholly outside each frame, never cut by an edge."""
    pages = drawn_pages(_built().model).values()
    assert [
        t.text for d in pages for o in d.outlines for t in d.texts if any(_cuts(t.box, a, b) for a, b in pairwise((*o.points, o.points[0])))
    ] == []


def test_no_tag_ink_touches_a_frame_line() -> None:
    pages = drawn_pages(_built().model).values()
    assert [
        t.text for d in pages for o in d.outlines for t in d.texts if any(_cuts(t.box, a, b, 1) for a, b in pairwise((*o.points, o.points[0])))
    ] == []


def test_a_one_unit_margin_sees_an_edge_on_the_border() -> None:
    assert [_cuts(Box(0, 0, 2, 2), (2, -1), (2, 5), m) for m in (1, 0)] == [True, False]
