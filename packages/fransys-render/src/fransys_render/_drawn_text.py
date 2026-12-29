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
    """The tags of `text`, one per line: font size from the label style's capital height, placed by its corner.

    The lines stand one row of its box apart, the box layout sized, not symdef's own pitch (R6638.3).
    """
    font = library.font
    size_mm = float(printed_font_mm(library, Decimal(str(style.label_height_mm))))
    grid, m = library.grid, style.module_mm
    b = text.box
    box = Box(
        Point(from_divisions(grid, b.x), from_divisions(grid, b.y)),
        Point(from_divisions(grid, b.x + b.w), from_divisions(grid, b.y + b.h)),
    )
    placed = symdef.corner_text(box, text.anchor, size_mm / m, font, turn=text.turned)
    lines = text.text.split("\n")
    row = float(from_divisions(grid, b.w if text.turned else b.h)) * m / len(lines)
    x, y = placed.point.x * m, placed.point.y * m
    return "".join(
        symdef.text_tag(
            line,
            Point(x + i * row, y) if placed.turned else Point(x, y + i * row),
            size_mm,
            anchor=placed.anchor,
            font_family=style.label_family,
            font=font,
            turn=placed.turned,
            classes=text.kind,
            data=text.data,
        )
        for i, line in enumerate(lines)
    )
