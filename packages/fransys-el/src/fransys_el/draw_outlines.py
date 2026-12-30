"""One frame per core Outline, its es symbol and title from `frame_titles` (UO7, R900).

The hull and the title box come from the core; this draws them and computes none.
"""

from typing import TYPE_CHECKING

from fransys_layout.drawing import DrawnOutline, DrawnText

from .drawn_identity import text_data
from .drawn_ids import outline_id

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping

    from fransys_layout.core import CoreLayout
    from fransys_model.kernel import Id
    from fransys_model.layout import Page

__all__ = ["drawn_outlines", "outline_titles"]


def outline_titles(number: int, layout: CoreLayout, titles: Mapping[str, tuple[str, str]]) -> dict[str, str]:
    """The title each frame of the layout owes, by its drawn id: what the frame label is read back against."""
    return {outline_id(number, o.key, o.page, o.run): titles[o.key][1] for o in layout.annotations.outlines}


def drawn_outlines(
    number: int, layout: CoreLayout, pages: Mapping[int, Page], titles: Mapping[str, tuple[str, str]]
) -> Iterator[tuple[Id[Page], DrawnOutline]]:
    """The frames of the layout, each on its page, its title, when it has one, in the label slot at the top left."""
    for o in layout.annotations.outlines:
        b = o.box
        key, text = titles[o.key]
        corners = ((b.x, b.y), (b.x + b.w, b.y), (b.x + b.w, b.y + b.h), (b.x, b.y + b.h))
        ident = outline_id(number, o.key, o.page, o.run)
        label = DrawnText(text, o.label, "TAG", "NW", ident, data=text_data(ident)) if text else None
        unit = (("unit", o.key),) if key == "unit-outline" else ()  # a by-others frame's key names an item, not a unit
        yield pages[o.page].id, DrawnOutline(ident, key, corners, label, kind="outline", data=unit)
