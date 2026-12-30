"""The unit boundary outline, probed against the units worked example's
own real, laid-out geometry -- not `packages/fransys-render/tests/test_outlines.py`'s
hand-built placements, which prove the grouping and box math correct but cannot show
"""

from typing import Any, NamedTuple

import fransys as fr
import fransys_parts
from _core_boxes import box_rect, outline_rect
from _drawn_pages import drawn_pages, markers_in
from _factory import built as built_once
from _model_build_cover import CABINET_PAGES, printed, subject_name
from test_units_worked_example import _system_design

from electrical_symbols import LIBRARY
from fransys_layout.core import Box, overlaps
from fransys_layout.symbols import text_room_on
from fransys_model.layout import sheet_format_of


def _build_system():
    parts = fransys_parts.load("demo_parts")
    d, _field1, _field2 = _system_design(parts)
    return built_once(parts, *printed(d.draft()))


def _box(rect):
    x0, y0, x1, y1 = rect
    return Box(x0, y0, x1 - x0, y1 - y0)


# Per cabinet: its own page, the board unit's own set, and its fed field devices' page (UNIT-SCOPE).
# Only the cabinet's own page holds an outline: the board's `X1`, a black box, beside `X2`'s two terminals.
_EXPECTED_SYSTEM_PAGE_COUNT = 6
_EXPECTED_GROUP_COUNT = 2
_EXPECTED_NON_MEMBERS_PER_GROUP = 2


def test_every_outline_group_encloses_its_own_members_and_nothing_else():
    """The acceptance line, against real geometry: "encloses every black-box function on the
    page and nothing else". Layout owns the outline (layout-0153): for every drawn outline,
    every member's body lies inside its rectangle, no other symbol's body on that page
    """
    result = _build_system()
    model = result.model

    drawings = drawn_pages(model)
    assert len(drawings) == _EXPECTED_SYSTEM_PAGE_COUNT

    outlines = [(d, o) for d in drawings.values() for o in d.outlines]
    titles = [o.label for _, o in outlines if o.label is not None]
    text_height = text_room_on(model, sheet_format_of(model, None), LIBRARY)
    for drawing, outline in outlines:
        box = outline_rect(outline)
        marks = markers_in(drawing)
        bodies = [box_rect(symbol) for symbol in drawing.symbols if symbol not in marks and symbol.key != "wire-marking"]
        members = [b for b in bodies if overlaps(_box(box), _box(b))]
        assert len(members) == 1, "the outline encloses the board's black box and nothing else"
        for m_min_x, m_min_y, m_max_x, m_max_y in members:
            assert box[0] <= m_min_x
            assert box[1] <= m_min_y
            assert m_max_x <= box[2]
            assert m_max_y <= box[3]
        assert len([b for b in bodies if b not in members]) == _EXPECTED_NON_MEMBERS_PER_GROUP

        assert outline.label is not None
        title = outline.label.box
        assert title.y >= 0
        # A one-member outline ends a harness (layout-0153): its title stands inside, between its edges
        assert box[0] < title.x
        assert box[1] < title.y
        assert title.y + text_height < box[3]

    assert len(outlines) == _EXPECTED_GROUP_COUNT
    assert len(titles) == _EXPECTED_GROUP_COUNT


def test_every_unit_outline_and_its_title_stay_inside_the_content_box() -> None:
    """R3: a black box at the content box's left edge keeps its frame and title
    inside it, so no `OUT_OF_CONTENT_BOX`. Can-fail, checked by hand: without the clamp in
    `_outlines` a title starts left of the content box and both assertions fail."""
    result = _build_system()
    outlines = [o for d in drawn_pages(result.model).values() for o in d.outlines]
    titles = [o.label.box for o in outlines if o.label is not None]
    assert all(outline_rect(o)[0] >= 0 for o in outlines)
    assert all(t.x >= 0 for t in titles)


class _CabIo(NamedTuple):
    X1: fr.TerminalStrip


class _NoIo(NamedTuple):
    pass


@fr.unit("demo-cab", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _cab(u: Any) -> _CabIo:
    return _CabIo(u.terminal_strip("X1", "DEMO-TB-2.5-TWIN", 2, interface=(1, 2)))


@fr.unit("demo-skid", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _skid(u: Any) -> _NoIo:
    cab = u.add(_cab, "N")
    for i in (1, 2):
        with u.group(f"V{i}", f"Valve {i}"):
            valve = u.device(f"V{i}", "DEMO-ACT-4P-2SW")
            cable = u.cable(f"W{i}", "DEMO-CBL-8G0.75", length_m=5)
            cable.core(1, cab.X1[1].outer, valve.power[1])
            cable.core(2, cab.X1[2].outer, valve.power[2])
    return _NoIo()


def test_a_unit_nested_in_a_skid_draws_its_frame_where_its_terminals_are_replicated(tmp_path) -> None:
    """R833, R1093: the replicas of `demo-cab` in the skid's function sets draw one frame, titled by the unit, with room (no OUTLINE_NO_ROOM)."""
    (tmp_path / "c.md").write_text("# s\n")
    design = fr.design("demo_parts")
    design.add(_skid, "S1", location=None)
    docs = [fr.document(subject_name(n), n, pages=CABINET_PAGES, cover=tmp_path / "c.md") for n in ("demo-skid", "demo-cab")]
    result = built_once(design, *docs)
    frames = [o for d in drawn_pages(result.model).values() for o in d.outlines]
    assert [o.label.text for o in frames if o.label] == ["-N  demo-cab rev 1.1"]
    assert "OUTLINE_NO_ROOM" not in {f.code for f in result.findings}
