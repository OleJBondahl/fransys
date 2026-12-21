"""One `DrawnText` as a symdef `<text>` tag, placed by symdef's corner rule (render-0024)."""

from decimal import Decimal
from typing import TYPE_CHECKING

import symdef
from symdef import Box, Point, from_divisions

from ._numbers import printed_font_mm

if TYPE_CHECKING:
    from fransys_layout.drawing import DrawnText, Style

__all__ = ["text_tag"]


def text_tag(text: DrawnText, library: symdef.Library, style: Style) -> str:
    """The tag of `text`: font size from the label style's capital height, placed by its corner."""
    font = library.font
    size_mm = float(printed_font_mm(library, Decimal(str(style.label_height_mm))))
    grid, m = library.grid, style.module_mm
    b = text.box
    box = Box(
        Point(from_divisions(grid, b.x), from_divisions(grid, b.y)),
        Point(from_divisions(grid, b.x + b.w), from_divisions(grid, b.y + b.h)),
    )
    placed = symdef.corner_text(box, text.anchor, size_mm / m, font, turn=text.turned)
    return symdef.text_tag(
        text.text,
        Point(placed.point.x * m, placed.point.y * m),
        size_mm,
        anchor=placed.anchor,
        font_family=style.label_family,
        turn=placed.turned,
    )
