"""The where-lines under a terminal's tag and the ink box of a text in an annex."""

from dataclasses import replace

import pytest
from fransys_el import write_tables

from electrical_symbols import LIBRARY
from fransys_layout.core import Box
from fransys_layout.drawing import DrawnText


def _lines_under(text: DrawnText, monkeypatch: pytest.MonkeyPatch) -> list[DrawnText]:
    monkeypatch.setattr(write_tables, "where_link", lambda *_: None)
    rows = [("a", None), ("b", None), ("c", None)]
    monkeypatch.setattr(write_tables, "tag_places", lambda _m, _d, _f, here, _ports: [(f"p{r[0]}", r) for r in rows if r[0] != here[0]])
    monkeypatch.setattr(write_tables, "symbol_placements", lambda _m, _f, _ports: rows)
    return write_tables._lines(None, (LIBRARY, 3, "a", None), text, (), None)  # ty: ignore[invalid-argument-type] - doubles (R2997)


def test_where_lines_step_one_line_pitch_down_under_an_upright_tag_and_right_of_a_turned_one(monkeypatch: pytest.MonkeyPatch) -> None:
    """The step is the library's block pitch (one line pitch), not the tag box's height, which holds every reserved line."""
    tag = DrawnText("-X1:1", Box(10, 20, 30, 16), "TAG", "NW", "s")
    low = _lines_under(tag, monkeypatch)
    assert [t.box.x for t in low] == [10, 10]
    step = low[1].box.y - low[0].box.y
    assert 0 < step == low[0].box.y - tag.box.y < tag.box.h
    turned = _lines_under(replace(tag, box=Box(10, 20, 16, 30), anchor="SW", turned=True), monkeypatch)
    assert [t.box.x for t in turned] == [10 + step, 10 + 2 * step]
    assert all(t.turned and t.anchor == "SW" and t.box.y == tag.box.y for t in turned)  # TP6: every turned line starts at the annex top


def test_a_turned_text_in_a_taller_annex_stands_at_the_annex_top_nearest_its_terminal() -> None:
    """TP6 (owner Q1 a): the ink of a turned tag touches the top edge of its annex, however much of the annex it leaves free below."""
    annex = Box(10, 20, 16, 100)
    assert write_tables.line_box(annex, 30, 16, turned=True) == Box(10, 20, 16, 30)
    assert write_tables.line_box(annex, 30, 16, turned=False) == Box(10, 20, 30, 16)


@pytest.mark.parametrize(
    ("room", "moved"),
    [
        pytest.param(Box(0, 40, 60, 32), (30, 0), id="left of the body"),
        pytest.param(Box(100, 0, 60, 40), (0, 8), id="above the body"),
        pytest.param(Box(120, 80, 60, 40), (0, 0), id="after the body"),
        pytest.param(Box(80, 30, 60, 40), (0, 0), id="straddling the body"),
    ],
)
def test_a_labels_block_stands_at_the_side_of_its_room_that_faces_its_owner(room: Box, moved: tuple[int, int]) -> None:
    """R7302: the block moves as one, its lines left-aligned, only on an axis where the whole room lies before the body."""
    tag = DrawnText("-X1:1", Box(room.x, room.y, 20, 16), "TAG", "NW", "s")
    texts = [tag, replace(tag, box=Box(room.x, room.y + 16, 30, 16))]
    faced = write_tables._faced(texts, room, Box(100, 40, 20, 20))
    assert [(t.box.x - u.box.x, t.box.y - u.box.y) for t, u in zip(faced, texts, strict=True)] == [moved, moved]
