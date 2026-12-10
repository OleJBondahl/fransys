"""Field case: a strip supplied by others is marked "by others" in the unit's own schematic, block and cable drawings.
The bug: only the system document marked an external item, so the cabinet drawings showed the customer's strip as ours.
Fixed by the OUTLINES rule BO1 to BO4: a dashed outline per run and one "by others" note per item and page."""

import tempfile
from itertools import pairwise
from pathlib import Path
from typing import Any, NamedTuple

import fransys as fr
from _drawn_facts import symbol_boxes
from _drawn_pages import drawn_pages
from _factory import folded
from _field_designs import fc_design

from electrical_symbols import LIBRARY
from fransys_layout import lay_out_cables
from fransys_layout.geometry import Box, overlaps, translate
from fransys_model.derive import function_scopes
from fransys_model.derive.document_sets import printing_document
from fransys_model.derive.tag_text import external_note
from fransys_model.vocab.tables import documents, functions, items


class _Open(NamedTuple):
    pass


@fr.unit("demo-ext", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _ext(u: Any) -> _Open:
    k1 = u.device("K1", "DEMO-RLY-2CO-24")
    k2 = u.device("K2", "DEMO-RLY-2CO-24")
    x90 = u.terminal_strip("X90", None, 3, external=True)
    fr.series(x90[1].outer, k1.coil["A1"], wire=("WH", 0.5))
    cable = u.cable("W1", "DEMO-CBL-4G1.5", length_m=2)
    cable.core(1, x90[2].outer, k1.coil["A2"])
    cable.core(2, x90[3].outer, k2.coil["A1"])
    zero = u.terminal_strip("X91", "DEMO-TB-2.5", 1, rail=True)
    rail = u.terminal_strip("X92", "DEMO-TB-2.5", 1)
    u.dc_supply("PS1", plus=rail[1], minus=zero[1], voltage=24)
    fr.series(k2.coil["A2"], zero[1].outer, wire=("BU", 0.5))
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
        fr.DocumentPreset.CABINET_SCHEMATIC,
        "demo-ext",
        cover=root / "cover.md",
    )
    looms = fr.document(fr.DocumentPreset.SYSTEM, None, cover=root / "looms.md")
    return fr.build(d, schematic, looms)


def _outline_boxes() -> list[tuple[Any, Box]]:
    """Each external outline as (page, the box around its points)."""
    return [(page, _around(o.points)) for page, drawing in drawn_pages(_built().model).items() for o in drawing.outlines]


def _around(points: Any) -> Box:
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return Box(x=min(xs), y=min(ys), width=max(xs) - min(xs), height=max(ys) - min(ys))


def _symbols() -> list[tuple[Any, Any]]:
    """Every symbol the core path draws, as (page, symbol); the strip's are the terminals."""
    return [(page, s) for page, drawing in drawn_pages(_built().model).items() for s in drawing.symbols]


def test_the_strips_terminals_stand_in_dashed_outlines_with_one_note() -> None:
    """Each terminal is inside an outline, no other symbol is, and the frame carries no note (R2127)."""
    outlines = _outline_boxes()
    assert outlines

    def inside(page: Any, s: Any) -> bool:
        return any(p == page and o.x <= s.x <= o.x + o.width and o.y <= s.y <= o.y + o.height for p, o in outlines)

    assert [s.key == "terminal" for page, s in _symbols() if inside(page, s)] == [True] * 3
    notes = [
        t.text
        for drawing in drawn_pages(_built().model).values()
        for t in (*drawing.texts, *(o.label for o in drawing.outlines if o.label))
        if t.text == external_note()
    ]
    assert notes == []


def test_the_cable_end_box_of_the_strip_is_dashed() -> None:
    """In the unit's own cable block the end box of `X90` is dashed; the relays' are not."""
    laid = lay_out_cables(_built().model, LIBRARY)[0]
    dashed = [e.dashed for b in laid.blocks.values() if b.unit is not None for e in b.ends]
    assert dashed.count(True) == 1


def _body(s: Any) -> Box:
    """The body box of a drawn symbol, on the page."""

    return translate(symbol_boxes(s.key, poles=s.poles, orient=s.orient)[0], dx=s.x, dy=s.y)


def test_no_outline_box_holds_a_foreign_symbol() -> None:
    """BO6: the strip's terminals stand in two chain columns; a run is cut where K2 falls inside."""
    foreign = [(page, _body(s)) for page, s in _symbols() if s.key not in {"terminal", "contact-head"}]
    assert foreign
    assert _outline_boxes(), "no outline on the core Drawing: the check would pass over nothing"
    assert [(p, q) for p, o in _outline_boxes() for r, q in foreign if p == r and overlaps(o, q)] == []


def _edges(box: Box) -> list[tuple[int, int, int, int]]:
    """A box's four edges as segments (x1, y1, x2, y2)."""
    right, bottom = box.x + box.width, box.y + box.height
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
    bodies = [(page, _body(s)) for page, s in _symbols() if s.key not in {"terminal", "contact-head"}]
    bodies += [(page, _body(s)) for page, s in _symbols() if s.key == "terminal"]
    marks = _lines(cable=False) + _lines(cable=True) + [(page, edge) for page, box in bodies for edge in _edges(box)]
    edges = [(p, e) for p, o in _outline_boxes() for e in _edges(o)]
    assert edges
    assert [(e, s) for p, e in edges for q, s in marks if p == q and _lies_on(e, s)] == []


def test_no_harness_line_runs_along_a_routed_wire() -> None:
    """BO6-SHRINK: W1's trunk, moved off -X90:1's outline, never runs along the K1 to X90:1 wire."""
    wires, cables = _lines(cable=False), _lines(cable=True)
    assert wires
    assert cables, "the cable's trunk is drawn: the check would pass over nothing"
    assert [(c, w) for p, c in cables for q, w in wires if p == q and _lies_on(c, w)] == []


# BO6-SHRINK ratchet: harness lines drawn at tier 2 (along an outline by others); may only fall
_TIER_TWO_LINES = 0


def test_the_lines_along_an_outline_by_others_only_fall() -> None:
    """BO6-SHRINK: a line runs along an outline only where tier 1 found no path; ratchet, never up.

    Measured 0 over every field case's build (2026-10-14).
    """
    sides = [(p, e) for p, o in _outline_boxes() for e in _edges(o)]
    along = [(page, segment) for page, segment in _lines(cable=True) if any(p == page and _lies_on(segment, e) for p, e in sides)]
    assert len(along) <= _TIER_TWO_LINES


def test_every_external_outline_run_is_the_dashed_by_others_frame_with_its_label() -> None:
    """BY-OTHERS-P3 (R1256 O2 (c)): each run of the strip's frame is the `unit-outline-by-others` symbol with no corner text (R2127)."""
    outlines = [o for drawing in drawn_pages(_built().model).values() for o in drawing.outlines]
    assert outlines
    assert {o.key for o in outlines} == {"unit-outline-by-others"}
    assert [o.label for o in outlines] == [None] * len(outlines)


class _Skid(NamedTuple):
    out: fr.TerminalStrip


@fr.unit("demo-skid", revision=1, interface_version=1, date="2026-01-01", text="x", by="AB")
def _skid(u: Any) -> _Skid:
    return _Skid(u.terminal_strip("X1", "DEMO-TB-2.5", 3, interface=True))


def test_a_by_others_device_drawn_with_a_unit_prints_with_that_unit() -> None:
    """BY-OTHERS-DRAWN-WITH: M9, supplied by others at IGG and wired to the skid, prints on the skid's document, not the system's."""
    root = Path(tempfile.mkdtemp())
    (root / "cover.md").write_text("# Skid\n", encoding="utf-8")
    d = fc_design("Demo plant", customer="Demo Co", author="d", date="2026-01-01", text="first", created="AB")
    igg = d.location("IGG", "Other system")
    skid = d.add(_skid, "SKID")
    m9 = d.device("M9", None, external=True, pins=("U", "V", "W"), location=igg, drawn_with=skid)
    cable = d.cable("W11", "DEMO-CBL-4G1.5", length_m=25)
    for core, pin in enumerate("UVW", 1):
        cable.core(core, skid.out[core], getattr(m9, pin))
    result = fr.build(
        d,
        fr.document(fr.DocumentPreset.CABINET_SCHEMATIC, skid, cover=root / "cover.md"),
        fr.document(fr.DocumentPreset.SYSTEM, None, cover=root / "cover.md"),
    )
    model = result.model
    m9_id = next(i.id for i in items(model).values() if i.tag == "M9")
    function = next(f.id for f in functions(model).values() if f.item == m9_id)
    unit, location = function_scopes(model, function)[0]
    printed = printing_document(model, unit, location)
    assert printed is not None
    printer = documents(model)[printed]
    assert printer.unit is not None
    assert printer.preset is fr.DocumentPreset.CABINET_SCHEMATIC


def _cuts(box: Any, a: tuple[int, int], b: tuple[int, int]) -> bool:
    """Whether the orthogonal edge a-b passes the open interior of `box`."""
    (x1, y1), (x2, y2) = a, b
    if x1 == x2:
        return bool(box.x < x1 < box.x + box.w and min(y1, y2) < box.y + box.h and max(y1, y2) > box.y)
    return bool(box.y < y1 < box.y + box.h and min(x1, x2) < box.x + box.w and max(x1, x2) > box.x)


def test_no_frame_edge_passes_through_a_text() -> None:
    """TEXT-KEEPS A1: a framed terminal's tag stands wholly inside or wholly outside each frame, never cut by an edge."""
    pages = drawn_pages(_built().model).values()
    assert [
        t.text for d in pages for o in d.outlines for t in d.texts if any(_cuts(t.box, a, b) for a, b in pairwise((*o.points, o.points[0])))
    ] == []
