"""What the PDF's links, anchors and outline need from the model (NV2, NV3, PAGES-NAV, PDF-LINKS).

Reached as `fransys_model.derive.page_nav.<name>`, never re-exported from `derive/__init__.py`.
Page numbers and titles come from `pdf_page`, `sheet_title_text` and `page_title`; nothing here
formats them again.
"""

from decimal import Decimal
lazy from collections.abc import Iterable, Mapping

from fransys_model.layout import DrawingSet, FrameCell, LinkMarker, Page, layout_of, sheet_format_of
from fransys_model.vocab.tables import documents
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab import Function, Terminal
lazy from fransys_model.vocab.document import Document

from .document_pages import drawn_pages
from .document_sets import set_context
from .export_names import document_export_name
from .facts.contacts import device_coil, interlocked_coils
from .facts.house_settings import word
from .facts.roles import function_role
from .kinds import item_role
from .marker_text import marker_cell, marker_line_targets
from .memo import Memo
from .order import drawn_on_page, in_designation_order
from .order_placements import function_placements, stand_pins
from .page_destination import cell_destination, item_pages, sheet_title_text
from .page_headings import diagram_title
from .page_reference_text import page_reference_text
from .page_titles import page_title
from .placement_reads import port_function
from .rows_nav import OutlineSheet, PageAnchor, ReferenceLink
from .rows_sheet import DiagramSheet
from .tag_text import item_tag_text
lazy from .stub_text import Place

__all__ = [
    "OutlineSheet",
    "PageAnchor",
    "ReferenceLink",
    "coil_places",
    "interlock_places",
    "outline_sheets",
    "page_anchors",
    "reference_links",
    "same_pdf",
    "stand_places",
]


type Boxes = Mapping[Id[LinkMarker], tuple[int, int, int, int]]


def stand_places(model: Model, function: Id[Function]) -> tuple[tuple[Id[Terminal], Place], ...]:
    """Each stand pin, with its device's place, that a rail terminal's own conductors reach: the power symbol its replica stands for (R2993).

    A rail terminal drawn as a replica names where its symbol stands; the boundary wire's far end is no stand, so it gives none.
    """
    rows = function_placements(model)
    return tuple((far, place) for far in stand_pins(model, function) for place in rows.get(port_function(model, far), ()))


def _printed(model: Model) -> dict[Id[Document], frozenset[Id[Page]]]:
    """Each document's drawn pages, by id."""
    return {document: frozenset(page.id for page in drawn_pages(model, document)) for document in documents(model)}


_printed_pages = Memo(_printed)
_item_pages = Memo(item_pages)


def same_pdf(model: Model, own_page: Page, target_page: Page, document: Id[Document] | None) -> bool:
    """Whether a reference from `own_page` to `target_page` stays in the PDF of `document`: both are drawn pages of it.

    A target in another document's PDF, or in no PDF, gets no link: its `p<n>` label would name this PDF's page n (PDF-LINKS R3).
    """
    ids = _printed_pages(model).get(document, frozenset())
    return own_page.id in ids and target_page.id in ids


def coil_places(model: Model, document: Id[Document] | None, contact: Id[Function], page: Id[Page]) -> tuple[Place, ...]:
    """The coil's place a plain contact's tag on `page` names: none when its device's one coil stands on `page`, or it has no one coil.

    A coil placed more than once is named where the PDF of `page` draws it, else at its first placement (R6614).
    """
    coil = device_coil(model, contact) if function_role(model, contact).plain_contact else None
    rows = () if coil is None else function_placements(model).get(coil, ())
    if not rows or any(at[0] == page for at in rows):
        return ()
    return (_reached(model, document, rows, page),)


def _reached(model: Model, document: Id[Document] | None, rows: tuple[Place, ...], page: Id[Page]) -> Place:
    """The place of `rows` the PDF of `document` draws beside `page`, else the first."""
    pages = layout_of(model, Page)
    return next((at for at in rows if same_pdf(model, pages[page], pages[at[0]], document)), rows[0])


def interlock_places(model: Model, document: Id[Document] | None, function: Id[Function], page: Id[Page]) -> tuple[tuple[str, Place | None], ...]:
    """The lines an interlocked device's coil prints under its tag on `page`: `interlock -K2` per partner (R7325).

    Each comes with the place of the partner's coil, picked as in `coil_places`; `None` when that coil is drawn nowhere.
    """
    coils = interlocked_coils(model, function)
    unit = set_context(layout_of(model, DrawingSet)[layout_of(model, Page)[page].drawing_set])
    rows = function_placements(model)
    return tuple(
        (
            f"{word(model, 'interlock')} {item_tag_text(model, item, unit=unit)}",
            _reached(model, document, at, page) if (at := rows.get(coils[item])) else None,
        )
        for item in in_designation_order(model, coils)
    )


def reference_links(model: Model, document: Id[Document], page_id: Id[Page], boxes: Boxes) -> tuple[ReferenceLink, ...]:
    """The links on page `page_id` of `document`'s PDF: one per line of each link marker's `boxes` entry, each `(x, y, width, height)` in G (NV2).

    The facade measures each box from the drawn marker (SY7); this slices it into its printed lines and gives each its
    end's cell on that end's page, even the same page (R2, R3). A line whose end is
    in another PDF, or names no end, has no link.
    """
    pages = layout_of(model, Page)
    page = pages[page_id]
    found = []
    for marker in drawn_on_page(model, LinkMarker, page):
        targets = marker_line_targets(model, document, marker)
        for box, end in zip(_slices(boxes[marker.id], len(targets)), targets, strict=True):
            to = (end.page, _end_cell(model, end)) if isinstance(end, LinkMarker) else end
            if to is not None and same_pdf(model, page, pages[to[0]], document):
                (x, y, width, height), target = box, cell_destination(model, document, pages[to[0]], to[1])
                found.append(ReferenceLink(x=x, y=y, width=width, height=height, target=target))
    return tuple(found)


def _end_cell(model: Model, end: LinkMarker) -> FrameCell:
    """The frame cell of the marker `end`."""
    column, row = marker_cell(model, end)
    return FrameCell(column=column, row=row)


def _slices(box: tuple[int, int, int, int], count: int) -> list[tuple[int, int, int, int]]:
    """`box` cut into `count` equal strips, top to bottom."""
    x, y, width, height = box
    return [(x, y + height * i // count, width, height * (i + 1) // count - height * i // count) for i in range(count)]


def page_anchors(model: Model, document: Id[Document], page_id: Id[Page], targets: frozenset[str]) -> tuple[PageAnchor, ...]:
    """The destination of every cell on page `page_id` that is in `targets`, the links of the whole PDF: its top-left corner in mm (PDF-LINKS R5b)."""
    page = layout_of(model, Page)[page_id]
    sheet = sheet_format_of(model, page.sheet_format)
    column, row = Decimal(sheet.content_width_mm) / sheet.frame_columns, Decimal(sheet.content_height_mm) / sheet.frame_rows
    cells = (FrameCell(column=c + 1, row=chr(ord("A") + r)) for c in range(sheet.frame_columns) for r in range(sheet.frame_rows))
    return tuple(
        PageAnchor(label=label, x=sheet.content_x_mm + column * (cell.column - 1), y=sheet.content_y_mm + row * (ord(cell.row) - ord("A")))
        for cell in cells
        if (label := cell_destination(model, document, page, cell)) in targets
    )


def outline_sheets(model: Model, document: Id[Document], sheets: Iterable[Id[Page] | DiagramSheet]) -> tuple[OutlineSheet, ...]:
    """One entry per sheet (a page id or a diagram sheet), in order: "3: Pump 1", its devices beneath (NV3, pdf-0029)."""
    out = []
    for given in sheets:
        if isinstance(given, DiagramSheet):
            sheet, title, entries = given, diagram_title(model), ()
        else:
            sheet = layout_of(model, Page)[given]
            # the file and destination `item_pages` lists this page under, for this document
            here = (document_export_name(documents(model)[document]), page_reference_text(model, document, sheet))
            found = (i for i, at in _item_pages(model).items() if any((p.file, p.destination) == here for p in at))
            devices = in_designation_order(model, (i for i in found if not ((role := item_role(model, i)).terminal or role.connector)))
            unit = set_context(layout_of(model, DrawingSet)[sheet.drawing_set])  # the tags print as the sheet draws them
            title, entries = page_title(model, sheet), tuple(dict.fromkeys(item_tag_text(model, i, unit=unit) for i in devices))
        out.append(
            OutlineSheet(
                destination=page_reference_text(model, document, sheet),
                title=sheet_title_text(model, document, sheet, title),
                entries=entries,
            )
        )
    return tuple(out)
