"""The where-lines under a placed terminal's tag, and the ink box of a text in an annex."""

from dataclasses import replace
from typing import TYPE_CHECKING

from fransys_layout.core import Box
from fransys_layout.drawing import Drawing, DrawnText
from fransys_layout.symbols import line_pitch, text_room_on, text_width_g
from fransys_model.derive import function_placements, function_role
from fransys_model.derive.order import in_place_order
from fransys_model.layout import Page, layout_of, sheet_format_of

from .drawn_subjects import drawn_subjects
from .drawn_where import where_link, where_places, where_text

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from electrical_symbols import Library
    from fransys_model.kernel import Id, Model
    from fransys_model.layout import FrameCell
    from fransys_model.vocab import Function

    from .placement_kit import SymbolKit

__all__ = ["line_box", "place_texts"]


def line_box(box: Box, width: int, height: int, *, turned: bool, offset: int = 0) -> Box:
    """The ink box of a text `width` long in the annex `box`, `offset` along its stack; a turned one stands at the annex top (TP6)."""
    return Box(box.x + offset, box.y, height, width) if turned else Box(box.x, box.y + offset, width, height)


def _lines(
    model: Model, on: tuple[Library, int, Id[Page]], text: DrawnText, rows: Sequence[tuple[Id[Page], FrameCell]], function: Id[Function]
) -> list[DrawnText]:
    """The where lines under the tag `text`: one per placement of its terminal off its page and one per stand it names, a line pitch apart.

    A turned tag reads bottom-up, so its lines stack to the right, each its own thickness wide, from the tag's start.
    """
    library, height, page = on
    here = next((r for r in rows if r[0] == page), None)
    if here is None:
        return []
    step, lines = (
        line_pitch(library, height),
        [(where_text(model, here, there), where_link(model, here, there)) for there in where_places(model, function, page)],
    )
    found = []
    for i, (line, link) in enumerate(lines):
        width = text_width_g(library.font, line, height=height)
        box = line_box(text.box, width, height, turned=text.turned, offset=step * (i + 1))
        found.append(DrawnText(line, box, "WHERE", "SW" if text.turned else "NW", text.owner, text.turned, link))
    return found


def _where(model: Model, kit: SymbolKit, library: Library, drawings: Mapping[Id[Page], Drawing]) -> dict[Id[Page], tuple[DrawnText, ...]]:
    """The where-text under each tag of a placed terminal: one line per other placement (R1397, R1571).

    `where_text` of each other placement, from the Membership rows, one line below the last.
    """
    rows = function_placements(model)
    owner = drawn_subjects(model, kit)
    found: dict[Id[Page], tuple[DrawnText, ...]] = {}
    pages = layout_of(model, Page)
    for page, drawing in drawings.items():
        height = text_room_on(model, sheet_format_of(model, pages[page].sheet_format), library)
        tagged = [(t, owner.get(t.owner or "")) for t in drawing.texts if t.owner in owner]
        found[page] = tuple(
            line
            for t, f in tagged
            if f is not None and function_role(model, f).terminal
            for line in _lines(model, (library, height, page), t, rows.get(f, ()), f)
        )
    return found


def place_texts(model: Model, kit: SymbolKit, library: Library, drawings: Mapping[Id[Page], Drawing]) -> dict[Id[Page], Drawing]:
    """`drawings` with every text that names another placement: a terminal's where-text.

    Placement reserves a stand-in width; once every set is laid, the places are in `model`'s
    `layout.membership` rows.
    """
    where = _where(model, kit, library, drawings)
    return {
        page: replace(drawing, texts=in_place_order((t.box.y, t.box.x, t) for t in (*drawing.texts, *where[page])))
        for page, drawing in drawings.items()
    }
