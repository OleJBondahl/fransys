"""A placed sheet wider than its limit wraps into rows (OVERVIEW-C1), on plain boxes and lines.

Each test names what breaks it. The sheets are rows of boxes `PITCH` apart, joined in a chain.
"""

from typing import Any

from fransys_layout.engines.overview.sheet_values import DiagramBox, DiagramLine, PlacedSheet
from fransys_layout.engines.overview.sizes import TEXT_LEAD
from fransys_layout.engines.overview.wrap import extent, wrapped
from fransys_layout.engines.overview.wrap_route import clear
from fransys_layout.geometry import WIRING_GRID, Point
from fransys_model.kernel import Id

PITCH = 112
BOX_W, BOX_H = 32, 48
WIDTH = 480


def _wrap(sheet: PlacedSheet, width: int, track_pitch: int = WIRING_GRID) -> PlacedSheet:
    return wrapped(sheet, width, 8, pitch=track_pitch, lead=TEXT_LEAD)


def _box(n: int) -> DiagramBox:
    return DiagramBox(
        box=Id(kind="item", value=f"b{n}"),
        dashed=False,
        texts=(),
        x=16 + n * PITCH,
        y=56,
        width=BOX_W,
        height=BOX_H,
        tabs=(),
    )


def _line(a: int, b: int) -> DiagramLine:
    start, end = _box(a), _box(b)
    points = (Point(x=start.x + BOX_W, y=80), Point(x=end.x, y=80))
    return DiagramLine(
        cable=Id(kind="item", value=f"c{a}"),
        a=start.box,
        b=end.box,
        label="",
        points=points,
        text_x=0,
        text_y=0,
    )


def _sheet(count: int, extra: tuple[DiagramLine, ...] = ()) -> PlacedSheet:
    boxes = tuple(_box(n) for n in range(count))
    lines = tuple(_line(n, n + 1) for n in range(count - 1)) + extra
    return PlacedSheet(number=1, boxes=boxes, lines=lines, markers=())


def _rows(sheet: PlacedSheet) -> list[list[Any]]:
    rows: dict[int, list[Any]] = {}
    for box in sheet.boxes:
        rows.setdefault(box.y, []).append(box)
    return [sorted(rows[y], key=lambda b: b.x) for y in sorted(rows)]


def test_a_sheet_within_its_width_is_returned_as_it_is() -> None:
    """Breaks if a sheet that fits is moved or copied."""
    sheet = _sheet(3)
    assert _wrap(sheet, WIDTH) is sheet


def test_a_wide_row_wraps_to_the_width() -> None:
    """Breaks if the sheet stays wider than the limit or stays one row."""
    out = _wrap(_sheet(12), WIDTH)
    left, _, right, _ = extent(out)
    assert right - left <= WIDTH
    assert len(_rows(out)) > 1


def test_the_rows_keep_the_chain_order_and_the_boxes_keep_their_size() -> None:
    """Breaks if a wrap shuffles boxes or resizes one."""
    out = _wrap(_sheet(12), WIDTH)
    assert [b.box for row in _rows(out) for b in row] == [Id(kind="item", value=f"b{n}") for n in range(12)]
    assert {(b.width, b.height) for b in out.boxes} == {(BOX_W, BOX_H)}


def test_a_folded_line_runs_from_one_box_edge_to_the_next_and_touches_no_box() -> None:
    """Breaks if a fold route leaves its box's side, misses the next box, or crosses a box."""
    out = _wrap(_sheet(12), WIDTH)
    boxes = {b.box: b for b in out.boxes}
    folded = [ln for ln in out.lines if len(ln.points) > 2]
    assert folded
    for ln in folded:
        assert ln.points[0].x == boxes[ln.a].x + BOX_W
        assert ln.points[-1] == Point(x=boxes[ln.b].x, y=ln.points[-1].y)
    assert clear([ln.points for ln in folded], out.boxes, [ln.points for ln in out.lines])


def test_a_fold_runs_its_track_pitch_past_its_row_end() -> None:
    """Breaks if the wrap types its own track pitch in place of the caller's."""
    for track_pitch in (WIRING_GRID, 2 * WIRING_GRID):
        out = _wrap(_sheet(12), WIDTH, track_pitch)
        boxes = {b.box: b for b in out.boxes}
        folded = [ln for ln in out.lines if len(ln.points) > 2]
        assert folded
        for ln in folded:
            row_end = max(b.x + b.width for b in out.boxes if b.y == boxes[ln.a].y)
            assert ln.points[1].x - row_end == track_pitch


def test_a_line_over_more_than_one_row_leaves_the_sheet_as_it_was() -> None:
    """Breaks if a wrap routes a line it cannot, instead of keeping the sheet."""
    sheet = _sheet(12, (_line(0, 11),))
    assert _wrap(sheet, WIDTH) is sheet


def test_a_column_wider_than_the_limit_leaves_the_sheet_as_it_was() -> None:
    """Breaks if a wrap cuts inside a column."""
    sheet = _sheet(12)
    assert _wrap(sheet, BOX_W - 8) is sheet
