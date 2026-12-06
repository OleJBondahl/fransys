"""The page `Drawing` values straight from a `CoreLayout` (FLIP-NOW F7).

`draw_set` builds one drawing set's symbols, wires and texts.
`finish_drawings` adds the reference markers.

Transitional residue: the marker text and `#n` are `fransys_model.derive` functions that
read `LinkMarker` records. `finish_drawings` puts the in-memory markers, built as `link_markers`
builds them, into a scratch model that it never returns or stores. When those functions take
plain values this residue goes.
"""

from dataclasses import replace
from typing import TYPE_CHECKING

from electrical_symbols import library_version
from fransys_layout.core import Box
from fransys_layout.drawing import Drawing, DrawnOutline, DrawnRow, DrawnSymbol, DrawnText, DrawnWire
from fransys_layout.symbols import ink_boxes, text_room_on, text_width_g
from fransys_model.derive import build_indexes, function_item, ordered_pages, printed_strip_tag, printed_tag
from fransys_model.derive.order import in_place_order
from fransys_model.kernel import evolve, render_id
from fransys_model.layout import sheet_format_of

from .draw_outlines import drawn_outlines
from .draw_power import power_leads, power_marks
from .draw_symbols import junction_dots, placed_symbols
from .drawn_identity import built_symbol, ports_of
from .drawn_ids import core_symbol_id, wire_id
from .drawn_texts import box_rows
from .kit_keys import function_of
from .placement_ids import symbol_key
from .placement_kit import refuse
from .placement_nets import net_ports
from .placement_options import sheet_area
from .placement_tables import is_table_spot
from .read_markers import drawn_marker
from .scopes import frame_titles
from .write_markings import marking_slots
from .write_power import power_symbols
from .write_tables import line_box, table_heads, table_texts
from .write_texts import symbol_keys

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Mapping
    from collections.abc import Set as AbstractSet

    from electrical_symbols import Library
    from fransys_layout.core import CoreLayout, Wire
    from fransys_model.kernel import Id, Model, Origin
    from fransys_model.layout import LinkMarker, Page

    from .placement_kit import PickKey
    from .write_pages import Written

__all__ = ["alone_of", "draw_set", "finish_drawings"]

_KEY = ("layout", "core")


def _wires(wires: Iterable[Wire], model: Model, pages: Mapping[int, Page], number: int) -> list[tuple[Id[Page], DrawnWire]]:
    """One wire per core wire of drawing set `number`; the set number is in the id.

    A wire's port on two nets is refused: a net can have wires in two sets, a port is on one net.
    """
    lead_of, nets_of = net_ports(model), build_indexes(model).nets_by_port
    found = []
    for i, w in enumerate(wires):
        lead = lead_of.get(w.net)
        if lead is not None and len(nets_of.get(lead, ())) > 1:
            refuse(f"port {w.net}", f"is on {len(nets_of[lead])} nets; put it on one net")
        style = "trunk" if w.lane is not None else "wire"
        found.append((pages[w.page].id, DrawnWire(id=wire_id(number, w.net, i), points=tuple(w.points), style=style, net=w.net)))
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


def _tag(w: Written, keys: Mapping[str, PickKey], strips: Mapping[str, str], owner: str, alone: AbstractSet[str]) -> str | None:
    """The text of the label of `owner`: a symbol's tag (full when `alone` in its run), or a run's strip tag (the strip owns it); else None."""
    if owner in keys:
        return printed_tag(w.model, keys[owner], unit=w.within, alone=owner in alone)
    return printed_strip_tag(w.model, keys[strips[owner]], unit=w.within) if owner in strips else None


def alone_of(layout: CoreLayout) -> set[str]:
    """The symbols alone in their run: a strip terminal there prints its full tag (el-0125)."""
    return {r.members[0] for page in layout.placement.pages for r in page.runs if len(r.members) == 1}


def _labels(w: Written, keys: Mapping[str, PickKey]) -> list[tuple[Id[Page], DrawnText]]:
    """One TAG text per core label, anchored NW at the label's box (CORE-TEXTS A); its box is its own line, the rest are the where lines'."""
    model, pages = w.model, w.pages
    runs = [r for page in w.layout.placement.pages for r in page.runs]
    strips = {r.strip: r.members[0] for r in runs}
    alone = alone_of(w.layout)
    found = []
    for label in (a for a in w.layout.annotations.annexes if not is_table_spot(a.spot)):
        text = _tag(w, keys, strips, label.owner, alone) if label.page in pages else None
        if text is None:
            refuse(
                f"label of {label.owner} on page {label.page}",
                "the label's symbol or page is not in the written layout: pass the build's kit",
                label.owner,
            )
        page = pages[label.page]
        height = text_room_on(model, sheet_format_of(model, page.sheet_format), w.library)
        turned = label.turned
        box = line_box(label.box, text_width_g(w.library.font, text, height=height), height, turned=turned)
        found.append(
            (
                page.id,
                DrawnText(text, box, "TAG", "SW" if turned else "NW", core_symbol_id(label.owner) if label.owner in keys else label.owner, turned),
            )
        )
    return found


def _inked(w: Written, items: Iterable[tuple[Id[Page], DrawnSymbol]]) -> Iterator[tuple[Id[Page], DrawnSymbol]]:
    """Each symbol with the page box of the ink symdef gives the strings in its slots (TEXT-BOX-MEASURED)."""
    by_id = {p.id: p for p in w.pages.values()}
    for page, s in items:
        height = text_room_on(w.model, sheet_format_of(w.model, by_id[page].sheet_format), w.library)
        boxes = ink_boxes(built_symbol(s, w.library), s.orient, dict(s.slots), w.library, height)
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


def draw_set(w: Written) -> dict[Id[Page], Drawing]:
    """The drawing of each page of one set of `unit`, without its reference markers.

    Symbols, wires and texts draw top-down, left to right, so no id decides the bytes (NUMBER-SORT).
    """
    model, layout, kit, pages = w.model, w.layout, w.kit, w.pages
    ports = ports_of(model, kit)
    shown = _shown(w, ports)
    marks = {symbol_key(model, f): marking_slots(model, pick, w.library) for f, pick in kit.items()}
    texts_of = table_texts(model, kit)
    wires = tuple(w for page in layout.routes.pages for w in page.wires)
    powers = power_symbols(model, layout, pages, kit, ("", w.owner.number))
    symbols = _in_place_order(
        _inked(
            w,
            (
                *placed_symbols(layout, w.problem, pages, shown, marks),
                *table_heads(layout, pages, texts_of),
                *junction_dots(layout, pages, w.library),
                *power_marks(model, powers, w.library),
            ),
        )
    )
    keys = symbol_keys(model, kit)
    texts = _in_place_order(_labels(w, keys))
    rows = _rows(w, keys)
    frames: dict[Id[Page], tuple[DrawnOutline, ...]] = {}
    for page, outline in drawn_outlines(layout, pages, frame_titles(model, kit), w.library):
        frames[page] = (*frames.get(page, ()), outline)
    drawn = _in_place_order((*_wires(wires, model, pages, w.owner.number), *power_leads(model, powers, layout.annotations.anchored)))
    return {
        page.id: Drawing(
            area=sheet_area(sheet_format_of(model, page.sheet_format)),
            symbols=symbols.get(page.id, ()),
            wires=drawn.get(page.id, ()),
            texts=texts.get(page.id, ()),
            outlines=frames.get(page.id, ()),
            library_version=library_version(),
            rows=rows.get(page.id, ()),
        )
        for page in pages.values()
    }


def finish_drawings(
    laid: Model,
    drawn: Mapping[Id[Page], Drawing],
    markers: Iterable[LinkMarker],
    origin: Origin,
    library: Library,
) -> dict[Id[Page], Drawing]:
    """The drawings of `laid`'s pages with their markers in.

    The pages come in the order they print. `laid` holds the pages; the markers are put into a
    scratch copy only (the residue named in the module docstring).
    """
    markers = tuple(markers)
    scratch = evolve(laid, put=markers, origin=origin)
    marks = [drawn_marker(scratch, marker, library) for marker in markers]
    by_page = _in_place_order((m.page, s) for m, s in zip(markers, marks, strict=True))
    found: dict[Id[Page], Drawing] = {}
    for page in ordered_pages(scratch):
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
