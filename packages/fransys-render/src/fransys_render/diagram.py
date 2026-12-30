"""Placed block diagrams to SVG, one full sheet per `fransys_layout.PlacedSheet` (render-0009)."""

from typing import TYPE_CHECKING

from symdef import from_divisions, group_mm, sheet_svg, stretch

from fransys_layout.symbols import text_room_on
from fransys_model.layout import sheet_for
from fransys_model.vocab import PageKind

from ._cable_pen import Pen
from ._diagram_boxes import box_parts
from ._diagram_lines import line_parts, marker_parts
from ._library import smallest_height_mm
from ._symbols import symbol_body

if TYPE_CHECKING:
    from electrical_symbols import Library
    from fransys_layout import DiagramLayout, PlacedFrame, PlacedSheet
    from fransys_model.kernel import Model


def _frame_parts(pen: Pen, frame: PlacedFrame) -> str:
    """A place frame: the `unit-outline` symbol stretched to its box, then its title."""
    symbol = pen.library.get("unit-outline")
    for axis, extent in (("x", frame.width), ("y", frame.height)):
        symbol = stretch(symbol, axis, from_divisions(pen.library.grid, extent))
    body = symbol_body(pen.library, symbol, pen.module_mm, pen.font_mm)
    return group_mm(body, (pen.at(frame.x), pen.at(frame.y))) + pen.text("frame", (frame.title_x, frame.title_y), frame.title)


def _sheet_body(pen: Pen, diagrams: DiagramLayout, sheet: PlacedSheet, reader: int) -> str:
    """The diagram of one sheet in content-box grid units: boxes, lines, then markers."""
    lines = sheet.lines
    body = [_frame_parts(pen, frame) for frame in sheet.frames]
    body += [box_parts(pen, box, lines, diagrams) for box in sheet.boxes]
    body += [line_parts(pen, ln) for ln in lines]
    body += [marker_parts(pen, marker, reader) for marker in sheet.markers]
    return "".join(body)


def _render_sheet(model: Model, pen: Pen, diagrams: DiagramLayout, sheet: PlacedSheet, reader: int) -> str:
    """One sheet's SVG at full sheet size; the diagram sits at the content box offset."""
    page = sheet_for(model, PageKind.BLOCK_DIAGRAM)
    body = group_mm(_sheet_body(pen, diagrams, sheet, reader), (page.content_x_mm, page.content_y_mm))
    return sheet_svg(page.width_mm, page.height_mm, body, margin_mm=0)


def diagram_sheets(model: Model, library: Library, diagrams: DiagramLayout, *, ink: str) -> frozendict[str, str]:
    """Render every block-diagram sheet of `diagrams` to SVG.

    One SVG per placed sheet and reading document, keyed `diagrams.keys`, in the engine's order. Each is
    the whole A2 sheet in mm with the diagram at the content box; the frame, grid and title block
    are pdf's. Every text is a `derive.block_diagram` function's. Pure.
    """
    sheets = [sheet for diagram in diagrams.diagrams for sheet in diagram.sheets]
    page = sheet_for(model, PageKind.BLOCK_DIAGRAM)
    pen = Pen(library, page.module_mm, smallest_height_mm(library), diagrams.text_pad, text_room_on(model, page, library), ink)
    drawn = zip(diagrams.keys, sheets, strict=True)
    return frozendict({key: _render_sheet(model, pen, diagrams, sheet, reader) for keys, sheet in drawn for reader, key in enumerate(keys)})
