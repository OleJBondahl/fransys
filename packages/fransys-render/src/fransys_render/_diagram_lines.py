"""The lines and cut markers of a diagram sheet: placed values drawn, texts from derive."""

from typing import TYPE_CHECKING, cast

from symdef import group_mm

from electrical_symbols import MARKER_FACING
from fransys_layout.symbols import CUT_MARKER, CUT_MARKER_SLOT, fitted_marker, frame_cell
from fransys_model.derive.block_diagram import diagram_marker_text
from fransys_model.layout import sheet_for
from fransys_model.vocab import PageKind

from ._symbols import symbol_body
from .draw import turn

if TYPE_CHECKING:
    from fransys_layout import DiagramLine, PlacedMarker
    from fransys_layout.core import Orientation
    from fransys_model.derive import DiagramSheet
    from fransys_model.kernel import Model

    from ._cable_pen import Pen


def line_parts(pen: Pen, line: DiagramLine) -> str:
    """One line as a polyline, its label centred on its text place."""
    points = tuple((p.x, p.y) for p in line.points)
    top = line.text_y - pen.font_g // 2
    return pen.wire("diagram_line", points) + pen.text("line", (line.text_x, top), line.label, middle=True)


def marker_parts(
    model: Model,
    pen: Pen,
    marker: PlacedMarker,
    seat: tuple[DiagramSheet, tuple[int, int]],
) -> str:
    """A cut marker: the es flag at the line end, its slot holding the partner's place.

    `seat` is the marker's own sheet and its partner marker's `(x, y)`.
    """
    column, row = frame_cell(pen.library, sheet_for(model, PageKind.BLOCK_DIAGRAM), *seat[1])
    text = diagram_marker_text(model, seat[0], marker.at_sheet, column, row)
    flag = fitted_marker(pen.library.get(CUT_MARKER), CUT_MARKER_SLOT, text, pen.library)
    turned = turn(flag, cast("Orientation", MARKER_FACING[marker.facing.name]))
    body = symbol_body(pen.library, turned, pen.module_mm, pen.font_mm, texts={CUT_MARKER_SLOT: text})
    return group_mm(body, (pen.at(marker.x), pen.at(marker.y)))
