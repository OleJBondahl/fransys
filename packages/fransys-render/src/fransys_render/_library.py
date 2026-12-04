"""Render's grid and font facts, read from the build's symbol `Library` (GRID-HOME SB9).

This drawing code dies at the switch to symdef-drawn pages, so it takes no model: every function
reads the `Library` the facade built for this build (the consumer's grid and font, SO-E).
"""

from decimal import Decimal
from typing import TYPE_CHECKING

from electrical_symbols import LIBRARY

if TYPE_CHECKING:
    from electrical_symbols import Library

__all__ = [
    "DIVISIONS",
    "font_family",
    "smallest_height_mm",
]

DIVISIONS = LIBRARY.grid.divisions_per_module  # fixed library data; no consumer setting changes it


def font_family(library: Library) -> str:
    """The family name the build's font is set in."""
    return library.font.family


def smallest_height_mm(library: Library) -> Decimal:
    """The build's smallest capital height in mm: the library's `smallest`, a label's height."""
    return Decimal(str(library.font.heights["smallest"]))
