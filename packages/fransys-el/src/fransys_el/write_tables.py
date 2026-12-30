"""The where-lines under a placed tag, the ink box of a text in an annex and where that ink stands in it."""

from dataclasses import replace
from typing import TYPE_CHECKING

from fransys_layout.core import Box
from fransys_layout.drawing import Drawing, DrawnText
from fransys_layout.symbols import line_pitch, text_room_on, text_width_g
from fransys_model.derive import symbol_placements
from fransys_model.derive.order import in_place_order
from fransys_model.layout import Page, layout_of, sheet_format_of

from .drawn_identity import text_data
from .drawn_netlist import pin_owner
from .drawn_subjects import drawn_subjects
from .drawn_where import tag_places, where_link

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from electrical_symbols import Library
    from fransys_model.kernel import Id, Model
    from fransys_model.vocab import Document, Function, Terminal

    from .placement_kit import SymbolKit

type Rooms = Mapping[tuple[Id[Page], int, int], Box]

__all__ = ["Rooms", "line_box", "line_count", "place_texts"]


def line_box(box: Box, width: int, height: int, *, turned: bool, offset: int = 0) -> Box:
    """The ink box of a text `width` long in the annex `box`, `offset` along its stack; a turned one stands at the annex top (TP6)."""
    return Box(box.x + offset, box.y, height, width) if turned else Box(box.x, box.y + offset, width, height)


def line_count(text: str) -> int:
    """The printed lines of a drawn `text`; a line stacked under it starts below the last one."""
    return text.count("\n") + 1


def _lines(
    model: Model, on: tuple[Library, int, Id[Page], Id[Document] | None], text: DrawnText, ports: tuple[Id[Terminal], ...], function: Id[Function]
) -> list[DrawnText]:
    """The where lines under the tag `text`, one per `tag_places` place, a line pitch apart.

    A turned tag reads bottom-up, so its lines stack to the right, each its own thickness wide, from the tag's start.
    """
    library, height, page, document = on
    here = next((r for r in symbol_placements(model, function, ports) if r[0] == page), None)
    if here is None:
        return []
    step, lines = (
        line_pitch(library, height),
        [(line, where_link(model, document, here, there)) for line, there in dict(tag_places(model, document, function, here, ports)).items()],
    )
    found = []
    for i, (line, link) in enumerate(lines):
        width = text_width_g(library.font, line, height=height)
        box = line_box(text.box, width, height, turned=text.turned, offset=step * (line_count(text.text) + i))
        corner = "SW" if text.turned else "NW"
        found.append(DrawnText(line, box, "WHERE", corner, text.owner, text.turned, link, text_data(text.owner, link)))
    return found


def _faced(texts: Sequence[DrawnText], room: Box, owner: Box) -> list[DrawnText]:
    """A label's `texts`, one block from the top-left of `room`, moved to the side of `room` facing `owner` where `room` lies before it."""
    right, bottom = room.x + room.w, room.y + room.h
    dx = max(right - max(t.box.x + t.box.w for t in texts), 0) if right <= owner.x else 0
    dy = max(bottom - max(t.box.y + t.box.h for t in texts), 0) if bottom <= owner.y else 0
    return [replace(t, box=Box(t.box.x + dx, t.box.y + dy, t.box.w, t.box.h)) for t in texts]


def place_texts(
    model: Model, kit: SymbolKit, on: tuple[Library, Id[Document] | None], drawings: Mapping[Id[Page], Drawing], rooms: Rooms
) -> dict[Id[Page], Drawing]:
    """`drawings` with every text that names another placement: a terminal's where-text and a contact's coil place.

    Placement reserves a stand-in width for a terminal and measures a contact's line (R6614); the places are in `layout.membership` rows.
    Under each tag, one line per `tag_places` place (R1397, R1571); both face their owner in the box of `rooms` at the tag's top-left.
    """
    library, document = on
    owner = drawn_subjects(model, kit)
    held = {sym: tuple(pins.values()) for sym, pins in pin_owner(model, kit).items()}
    pages = layout_of(model, Page)
    found: dict[Id[Page], Drawing] = {}
    for page, drawing in drawings.items():
        height = text_room_on(model, sheet_format_of(model, pages[page].sheet_format), library)
        bodies = {s.id: s.outline for s in drawing.symbols}
        texts: list[DrawnText] = []
        for text in drawing.texts:
            function = owner.get(text.owner or "")
            lines = [] if function is None else _lines(model, (library, height, page, document), text, held.get(text.owner or "", ()), function)
            room, body = rooms.get((page, text.box.x, text.box.y)), bodies.get(text.owner or "")
            texts.extend((text, *lines) if room is None or body is None else _faced((text, *lines), room, body))
        found[page] = replace(drawing, texts=in_place_order((t.box.y, t.box.x, t) for t in texts))
    return found
