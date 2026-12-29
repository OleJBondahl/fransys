"""Placed block diagrams to SVG, one full sheet per `fransys_layout.PlacedSheet` (render-0009)."""

from typing import TYPE_CHECKING

from symdef import group_mm, sheet_svg

from fransys_layout.symbols import text_room_on
from fransys_model.derive import DiagramSheet
from fransys_model.layout import sheet_for
from fransys_model.vocab import PageKind

from ._cable_pen import Pen
from ._constants import DIAGRAM_TEXT_PAD_G
from ._diagram_boxes import box_parts
from ._diagram_lines import line_parts, marker_parts
from ._library import smallest_height_mm
from .draw import DrawError

if TYPE_CHECKING:
    from electrical_symbols import Library
    from fransys_layout import DiagramLayout, PlacedDiagram, PlacedSheet
    from fransys_model.kernel import Model


def _sheet_body(model: Model, pen: Pen, diagram: PlacedDiagram, sheet: PlacedSheet) -> str:
    """The diagram of one sheet in content-box grid units: boxes, lines, then markers."""
    unit = diagram.unit
    lines = sheet.lines
    body = [box_parts(pen, box, lines) for box in sheet.boxes]
    body += [line_parts(pen, ln) for ln in lines]
    numbered = {other.number: other for other in diagram.sheets}
    for marker in sheet.markers:
        ends = (marker.cable, marker.a, marker.b)
        partner = next((m for m in numbered[marker.at_sheet].markers if (m.cable, m.a, m.b) == ends), None)
        if partner is None:
            msg = f"cut marker of cable {marker.cable} has no partner marker on sheet {marker.at_sheet}"
            raise DrawError(msg)
        seat = (DiagramSheet(reading=unit, number=sheet.number), (partner.x, partner.y))
        body.append(marker_parts(model, pen, marker, seat))
    return "".join(body)


def _render_sheet(model: Model, library: Library, diagram: PlacedDiagram, sheet: PlacedSheet, ink: str) -> str:
    """One sheet's SVG at full sheet size; the diagram sits at the content box offset."""
    page = sheet_for(model, PageKind.BLOCK_DIAGRAM)
    pen = Pen(library, page.module_mm, smallest_height_mm(library), DIAGRAM_TEXT_PAD_G, text_room_on(model, page, library), ink)
    body = group_mm(_sheet_body(model, pen, diagram, sheet), (page.content_x_mm, page.content_y_mm))
    return sheet_svg(page.width_mm, page.height_mm, body, margin_mm=0)


def diagram_sheets(model: Model, library: Library, diagrams: DiagramLayout, *, ink: str) -> frozendict[str, str]:
    """Render every block-diagram sheet of `diagrams` to SVG.

    One SVG per placed sheet, keyed `diagram_sheet_key`, in the engine's order. Each is the
    whole A2 sheet in mm with the diagram at the content box; the frame, grid and title block
    are pdf's. Every text is a `derive.block_diagram` function's. Pure.
    """
    sheets = [(diagram, sheet) for diagram in diagrams.diagrams for sheet in diagram.sheets]
    return frozendict({key: _render_sheet(model, library, diagram, sheet, ink) for key, (diagram, sheet) in zip(diagrams.keys, sheets, strict=True)})
