"""The page `Drawing` values straight from a `CoreLayout` (FLIP-NOW F7).

`draw_set` builds one drawing set's symbols, wires and texts.
`finish_drawings` adds the reference markers.

The marker text and `#n` are `fransys_model.derive` functions that read the `LinkMarker`
records `write_layout` put into the laid model; `finish_drawings` reads them from there.
"""

from dataclasses import replace
from typing import TYPE_CHECKING

from electrical_symbols import is_generic_box, library_version
from fransys_layout.core import Box
from fransys_layout.drawing import Drawing, DrawnOutline, DrawnRow, DrawnSymbol, DrawnText, DrawnWire, built_symbol
from fransys_layout.symbols import ink_boxes, label_sizes, text_room_on
from fransys_model.derive import (
    conductor_cables,
    function_item,
    item_tag_text,
    ordered_pages,
    printed_strip_tag,
    printed_tag,
)
from fransys_model.derive.order import in_place_order
from fransys_model.kernel import render_id
from fransys_model.layout import sheet_format_of

from .draw_outlines import drawn_outlines
from .draw_power import power_leads, power_marks
from .draw_symbols import junction_dots, placed_symbols
from .drawn_identity import designation_of, item_identity, net_identity, ports_of, text_data
from .drawn_ids import core_symbol_id, wire_id
from .drawn_texts import box_marks, box_rows
from .kit_keys import function_of
from .placement_ids import symbol_key
from .placement_kit import refuse
from .placement_nets import net_ports
from .placement_options import sheet_area
from .read_markers import drawn_marker
from .scopes import frame_titles
from .write_markings import marking_slots
from .write_power import power_symbols
from .write_tables import line_box
from .write_texts import symbol_keys

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Mapping
    from collections.abc import Set as AbstractSet

    from electrical_symbols import Library
    from fransys_layout.core import CoreLayout, Wire
    from fransys_model.kernel import Id, Model
    from fransys_model.layout import LinkMarker, Page
    from fransys_model.vocab import Document, Unit

    from .placement_kit import PickKey
    from .write_pages import Written

__all__ = ["alone_of", "draw_set", "finish_drawings", "strips_of"]


def _wires(wires: Iterable[Wire], model: Model, pages: Mapping[int, Page], number: int) -> list[tuple[Id[Page], DrawnWire]]:
    """One wire per core wire of drawing set `number`; the set number is in the id."""
    lead_of = net_ports(model)
    found = []
    for i, w in enumerate(wires):
        lead = lead_of[w.net]
        net = net_identity(model, lead)
        drawn = DrawnWire(id=wire_id(number, w.net, i), points=tuple(w.points), style="wire", net=net.net, kind="wire", data=net.data, title=net.name)
        found.append((pages[w.page].id, drawn))
    return found


def _place(item: DrawnSymbol | DrawnWire | DrawnText) -> tuple[int, int]:
    """The (y, x) an element draws at: a wire at its first point."""
    if isinstance(item, DrawnWire):
        x, y = item.points[0]
        return y, x
    if isinstance(item, DrawnText):
        return item.box.y, item.box.x
    return item.y, item.x


def _in_place_order[T: DrawnSymbol | DrawnWire | DrawnText](
    found: Iterable[tuple[Id[Page], T]],
) -> dict[Id[Page], tuple[T, ...]]:
    """The things by page, each page's top-down and left to right (`in_place_order`)."""
    pages: dict[Id[Page], list[T]] = {}
    for page, item in found:
        pages.setdefault(page, []).append(item)
    return {page: in_place_order((*_place(item), item) for item in items) for page, items in pages.items()}


def _tag(w: Written, keys: Mapping[str, PickKey], strips: Mapping[str, str], owner: str, *, alone: bool) -> str | None:
    """The text of the label of `owner`: a symbol's tag (full when `alone` in its run), or a run's strip tag (the strip owns it); else None."""
    if owner in keys:
        return printed_tag(w.model, keys[owner], unit=w.within, alone=alone, boxed=is_generic_box(w.kit[keys[owner]].key))
    return printed_strip_tag(w.model, keys[strips[owner]], unit=w.within) if owner in strips else None


def alone_of(layout: CoreLayout) -> set[tuple[int, str]]:
    """The symbols alone in their run, each with its page: a strip terminal there prints its full tag (el-0125)."""
    return {(page.page, r.members[0]) for page in layout.placement.pages for r in page.runs if not r.owes_strip_tag}


def strips_of(layout: CoreLayout) -> list[tuple[int, str, str]]:
    """Each run that owes a strip tag (STRIP-TAG-ONCE): its page, strip and first terminal."""
    return [(page.page, r.strip, r.members[0]) for page in layout.placement.pages for r in page.runs if r.owes_strip_tag]


def _cable_texts(model: Model, unit: Id[Unit] | None) -> dict[str, str]:
    """The name each cable's annex prints, by the cable's id."""
    return {c.value: item_tag_text(model, c, unit=unit) for c in conductor_cables(model).values()}


def _labels(w: Written, keys: Mapping[str, PickKey]) -> list[tuple[Id[Page], DrawnText]]:
    """One TAG text per core label, anchored NW at the label's box (CORE-TEXTS A); its box is the block placement sized (`label_sizes`)."""
    model, pages = w.model, w.pages
    strips = {strip: lead for _, strip, lead in strips_of(w.layout)}
    alone = alone_of(w.layout)
    cables = _cable_texts(model, w.within)
    found = []
    for label in w.layout.annotations.annexes:
        text = (
            (_tag(w, keys, strips, label.owner, alone=(label.page, label.owner) in alone) or cables.get(label.owner)) if label.page in pages else None
        )
        if text is None:
            refuse(
                f"label of {label.owner} on page {label.page}",
                "the label's symbol or page is not in the written layout: pass the build's kit",
                label.owner,
            )
        page = pages[label.page]
        height = text_room_on(model, sheet_format_of(model, page.sheet_format), w.library)
        turned, size = label.turned, label_sizes(w.library, text, height)
        box = line_box(label.box, size.w, size.h, turned=turned)
        owner = core_symbol_id(label.owner) if label.owner in keys else label.owner
        found.append((page.id, DrawnText(text, box, "TAG", "SW" if turned else "NW", owner, turned, data=text_data(owner))))
    return found


def _inked(
    model: Model, library: Library, pages: Mapping[Id[Page], Page], items: Iterable[tuple[Id[Page], DrawnSymbol]]
) -> Iterator[tuple[Id[Page], DrawnSymbol]]:
    """Each symbol, a marker too, with the page box of the ink symdef gives the strings in its slots (TEXT-BOX-MEASURED)."""
    for page, s in items:
        height = text_room_on(model, sheet_format_of(model, pages[page].sheet_format), library)
        boxes = ink_boxes(built_symbol(s, library), s.orient, dict(s.slots), library, height)
        ink = tuple((slot, Box(boxes[slot].x + s.x, boxes[slot].y + s.y, boxes[slot].w, boxes[slot].h)) for slot, _ in s.slots if slot in boxes)
        yield page, replace(s, slot_ink=ink)


def _rows(w: Written, keys: Mapping[str, PickKey]) -> dict[Id[Page], tuple[DrawnRow, ...]]:
    """The placed rows of each page (`CoreLayout.rows`), their devices as the item ids written `kind:value`, each item once."""
    found: dict[Id[Page], list[DrawnRow]] = {}
    for m in w.layout.rows:
        items = dict.fromkeys(render_id(function_item(w.model, function_of(w.model, keys[s]))) for s in m.devices)
        found.setdefault(w.pages[m.page].id, []).append(DrawnRow(tuple(items), m.height, m.width, m.term))
    return {page: tuple(rows) for page, rows in found.items()}


def _shown(w: Written, ports: Mapping[str, tuple[str, ...]]) -> dict[str, tuple[str, tuple[tuple[str, ...], ...], int, tuple[str, ...], bool]]:
    """Per symbol: its key, box rows, poles, ports, and whether the core laid its box turned."""
    return {
        (sym := symbol_key(w.model, f)): (
            pick.key,
            box_rows(w.model, pick),
            pick.poles,
            ports.get(sym, ()),
            sym in w.layout.narrow,
        )
        for f, pick in w.kit.items()
    }


def _faces(
    w: Written, keys: Mapping[str, PickKey], tagged: AbstractSet[str | None]
) -> dict[str, tuple[Mapping[str, str], str, tuple[tuple[str, str], ...], str]]:
    """Each symbol's (slots, class, `data-*`, title) by its symbol id; `data-ports` is its pins' markings in the kit's port order."""
    found = {}
    for sym, key in keys.items():
        pick = w.kit[key]
        slots = marking_slots(w.model, pick, w.library)
        printed = box_marks(w.model, pick) if is_generic_box(pick.key) else slots
        ports = " ".join(filter(None, printed.values()))
        designation = designation_of(w.model, key, w.within) if core_symbol_id(sym) in tagged else ""
        found[sym] = (slots, *item_identity(w.model, function_of(w.model, key), designation, ports))
    return found


def draw_set(w: Written) -> dict[Id[Page], Drawing]:
    """The drawing of each page of one set of `unit`, without its reference markers.

    Symbols, wires and texts draw top-down, left to right, so no id decides the bytes (NUMBER-SORT).
    """
    model, layout, kit, pages = w.model, w.layout, w.kit, w.pages
    ports = ports_of(model, kit)
    shown = _shown(w, ports)
    wires = tuple(w for page in layout.routes.pages for w in page.wires)
    powers = power_symbols(model, layout, pages, kit, ("", w.owner.number))
    keys = symbol_keys(model, kit)
    labels = _labels(w, keys)
    faces = _faces(w, keys, {t.owner for _, t in labels})
    symbols = _in_place_order(
        _inked(
            model,
            w.library,
            {p.id: p for p in w.pages.values()},
            (
                *placed_symbols(layout, w.problem, pages, shown, faces),
                *junction_dots(model, layout, pages, w.library),
                *power_marks(model, powers, w.library),
            ),
        )
    )
    texts = _in_place_order(labels)
    rows = _rows(w, keys)
    frames: dict[Id[Page], tuple[DrawnOutline, ...]] = {}
    for page, outline in drawn_outlines(w.owner.number, layout, pages, frame_titles(model, kit, w.within)):
        frames[page] = (*frames.get(page, ()), outline)
    drawn = _in_place_order((*_wires(wires, model, pages, w.owner.number), *power_leads(model, powers, layout.annotations.anchored)))
    return {
        page.id: Drawing(
            area=sheet_area(sheet_format_of(model, page.sheet_format)),
            symbols=symbols.get(page.id, ()),
            wires=drawn.get(page.id, ()),
            texts=texts.get(page.id, ()),
            outlines=frames.get(page.id, ()),
            library_version=library_version(w.library),
            rows=rows.get(page.id, ()),
        )
        for page in pages.values()
    }


def finish_drawings(
    laid: Model,
    drawn: Mapping[Id[Page], Drawing],
    markers: Iterable[LinkMarker],
    on: tuple[Library, tuple[str, ...]],
    document: Id[Document] | None,
) -> dict[Id[Page], Drawing]:
    """The drawings of `laid`'s pages with their markers in, as `document` prints them.

    The pages come in the order they print. `laid` holds the pages and the markers.
    A drawn page keeps its wires and texts and gains its markers after its symbols; a page not drawn is left out.
    """
    library, tints = on
    pages = {p.id: p for p in ordered_pages(laid)}
    marks = ((m.page, drawn_marker(laid, m, library, tints, document)) for m in markers if m.page in drawn)
    by_page = _in_place_order(_inked(laid, library, pages, marks))
    found: dict[Id[Page], Drawing] = {}
    for page in ordered_pages(laid):
        if page.id in drawn:
            old = drawn[page.id]
            found[page.id] = Drawing(
                old.area,
                (*old.symbols, *by_page.get(page.id, ())),
                old.wires,
                old.texts,
                old.outlines,
                old.library_version,
                old.rows,
            )
    return found
