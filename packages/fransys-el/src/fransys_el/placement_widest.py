"""The widest text a reference marker can print, which sizes the arrow (R350): the digit symdef measures widest and the line it makes."""

from typing import TYPE_CHECKING

from fransys_model.derive import position_room, widest_target_line
from fransys_model.layout import sheet_for
from fransys_model.vocab import PageKind

from .placement_views import marker_boxes
from .scopes import drawing_scopes

if TYPE_CHECKING:
    from electrical_symbols import Library
    from fransys_model.kernel import Id, Model
    from fransys_model.vocab import Unit

    from .placement_kit import SymbolKit

__all__ = ["widest_digit", "widest_line", "widest_place"]

PAGE_DIGITS = 2  # the page number digits a printed place is measured with (R6946.4)
_DIGITS = "123456789"  # 0 is no candidate: `widest_target_line` reads its numbers as ints, so 0 drops out


def widest_digit(library: Library, length: int) -> str:
    """The digit whose `length`-long run symdef measures widest as a marker line."""
    widest, best = _DIGITS[0], -1
    for digit in _DIGITS:
        width = marker_boxes(library, digit * length)["R0"].w
        if width > best:
            widest, best = digit, width
    return widest


def widest_line(model: Model, kit: SymbolKit, library: Library, unit: Id[Unit] | None) -> str:
    """The widest line an arrow of `unit`'s set can print: `#n-p<page>:<column><row>` and a `+k`, known only once the pages exist.

    Its numbers have the digits of the symbol count, at least `PAGE_DIGITS`; its column and row are the highest of any sheet, each digit the
    widest symdef measures. Only the symbols of `unit` count: a unit drawn alone reads nothing of its parent.
    """
    sheets = [sheet_for(model, kind) for kind in PageKind]
    count = sum(len(one.symbols) for one in drawing_scopes(model, kit) if one.of_unit == unit)
    digits = len(str(count).zfill(PAGE_DIGITS))
    columns = max(one.frame_columns for one in sheets)
    rows = max(one.frame_rows for one in sheets)
    sample = len(widest_target_line(model, digits, columns, rows, _DIGITS[0]))
    return widest_target_line(model, digits, columns, rows, widest_digit(library, sample))


def widest_place(model: Model, library: Library) -> str:
    """The widest far place a cut stub can print (KI-1075, R6366): `position_room` with `PAGE_DIGITS` page digits and any sheet's highest cell."""
    sheets = [sheet_for(model, kind) for kind in PageKind]
    frame = (max(one.frame_columns for one in sheets), max(one.frame_rows for one in sheets))
    sample = len(position_room(model, PAGE_DIGITS, frame, _DIGITS[0]))
    return position_room(model, PAGE_DIGITS, frame, widest_digit(library, sample))
