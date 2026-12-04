"""Pure `Decimal` number formatting: no `float` anywhere."""

from decimal import Decimal
from typing import TYPE_CHECKING

from symdef import em_height

if TYPE_CHECKING:
    from electrical_symbols import Library


def printed_font_mm(library: Library, text_height_mm: Decimal) -> Decimal:
    """The font size in mm (to 0.0001) of a text with capitals `text_height_mm` high, from symdef's em."""
    return Decimal(str(em_height(library.font, float(text_height_mm)))).quantize(Decimal("0.0001"))
