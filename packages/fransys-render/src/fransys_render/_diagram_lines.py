"""The lines and cut markers of a diagram sheet: placed values drawn with the texts they carry."""

from typing import TYPE_CHECKING, cast

from symdef import group_mm

from electrical_symbols import MARKER_FACING
from fransys_layout.symbols import CUT_MARKER, CUT_MARKER_SLOT, fitted_marker

from ._symbols import symbol_body
from .draw import turn

if TYPE_CHECKING:
    from fransys_layout import DiagramLine, PlacedMarker
    from fransys_layout.core import Orientation

    from ._cable_pen import Pen


def line_parts(pen: Pen, line: DiagramLine) -> str:
    """One line as a polyline, thick when it stands for several cores (WIRE-PEN), its label centred on its text place."""
    points = tuple((p.x, p.y) for p in line.points)
    top = line.text_y - pen.font_g // 2
    return pen.wire("trunk" if line.cores > 1 else "wire", points) + pen.text("line", (line.text_x, top), line.label, middle=True)


def marker_parts(pen: Pen, marker: PlacedMarker, reader: int) -> str:
    """A cut marker: the es flag at the line end, its slot holding the partner's place."""
    text = marker.texts[reader]
    flag = fitted_marker(pen.library.get(CUT_MARKER), CUT_MARKER_SLOT, text, pen.library)
    turned = turn(flag, cast("Orientation", MARKER_FACING[marker.facing.name]))
    body = symbol_body(pen.library, turned, pen.module_mm, pen.font_mm, texts={CUT_MARKER_SLOT: text})
    return group_mm(body, (pen.at(marker.x), pen.at(marker.y)))
