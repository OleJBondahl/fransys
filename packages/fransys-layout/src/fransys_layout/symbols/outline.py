"""The unit frame's room, read from the library (R889, R900): the margin and the label slot as one value, copied and never computed."""

from typing import TYPE_CHECKING

from fransys_layout.core.values import OutlineRoom, Size

from .shape import library_symbol, symbol_shape
from .text import text_width_g

if TYPE_CHECKING:
    from collections.abc import Mapping

    from .shape import SymbolLibrary

__all__ = ("outline_room",)

_KEY = "unit-outline"


def outline_room(library: SymbolLibrary, titles: Mapping[str, str] | None = None) -> OutlineRoom:
    """`[grid] outline_margin`, the `label` slot box and the body size of the `unit-outline` symbol, both in grid divisions.

    `titles` (frame key -> title text) gives each titled frame its label as wide as the title draws (OUTLINE-TITLE-ROOM).
    """
    shape = symbol_shape(library_symbol(library, _KEY), library)
    label = shape.slots["label"]
    widths = tuple((key, text_width_g(library.font, text, height=label.h)) for key, text in (titles or {}).items() if text)
    return OutlineRoom(library.grid.outline_margin, label, Size(shape.body.w, shape.body.h), widths)
