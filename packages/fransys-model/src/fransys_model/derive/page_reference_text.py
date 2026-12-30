"""The page fact and the text a page is named by wherever it is printed, one function (render-0018).

A page's number is its place in its PDF, counted from 1 on the cover (pdf-0054, model-0436, model-0462).
"""

from fransys_model.layout import Page, sheet_format_of
from fransys_model.vocab import PageKind
from fransys_model.vocab.tables import documents
lazy from fransys_model.kernel import Id, Model, render_id
lazy from fransys_model.layout import FrameCell
lazy from fransys_model.vocab.document import Document

from .memo import Memo
lazy from .document_pages import drawn_pages, ordered_pages
lazy from .document_reading import document_reading
lazy from .document_sets import set_printers
lazy from .facts.house_settings import diagram_count_of, frame_form_of, front_count_of, reference_text_of
lazy from .frame_labels import cell_labels
lazy from .frame_position import partner_position_text, position_text, row_letter
lazy from .page_presets import document_page_kinds
lazy from .rows_sheet import DiagramSheet, diagram_sheet_key

__all__ = [
    "covered_documents",
    "front_pages",
    "page_document",
    "page_reference_text",
    "pdf_page",
    "position_at",
    "position_room",
    "svg_keys",
]


def covered_documents(model: Model) -> tuple[Id[Document], ...]:
    """The documents that keep a cover: the ones whose front matter Typst counts and the facade stores."""
    return tuple(document for document in documents(model) if PageKind.COVER in document_page_kinds(model, document))


def front_pages(model: Model, document: Id[Document]) -> int:
    """The pages before the drawings in `document`'s PDF: Typst's count the facade stored with a cover, else 0."""
    return front_count_of(model, document) if document in covered_documents(model) else 0


def _kind_offset(model: Model, document: Id[Document], kind: PageKind) -> int:
    """The pages before the first page of `kind` in `document`'s PDF: the front pages, then the diagram sheets, in kind order.

    A kind the document does not keep is offset by every page of it.
    """
    kinds = document_page_kinds(model, document)
    before = kinds[: kinds.index(kind)] if kind in kinds else kinds
    # a count is read only for a kind before `kind`: the diagram count is not written while the diagrams are laid out (R4512)
    return (front_pages(model, document) if PageKind.COVER in before else 0) + (
        diagram_count_of(model, document) if PageKind.BLOCK_DIAGRAM in before else 0
    )


def _places(model: Model) -> dict[tuple[Id[Document] | None, Id[Page]], int]:
    """Each drawn page's number in the PDF that draws it; under `None` the number any other reader prints.

    A page no document prints (it already carries a warning) is counted among all pages, with no front.
    """
    found: dict[tuple[Id[Document] | None, Id[Page]], int] = {}
    for document in documents(model):
        offset = _kind_offset(model, document, PageKind.SCHEMATIC)
        for place, page in enumerate(drawn_pages(model, document), 1):
            found[document, page.id] = found[None, page.id] = offset + place
    loose = (page for page in ordered_pages(model) if (None, page.id) not in found)
    found.update({(None, page.id): place for place, page in enumerate(loose, 1)})
    return found


_places_of = Memo(_places)


def page_document(model: Model, page: Page, reader: Id[Document] | None = None) -> Id[Document] | None:
    """The document whose numbers a reader in `reader` sees for `page`: `reader` if it shows the page, else the first one that does."""
    keys = svg_keys(model, page)
    return reader if reader in keys else next(iter(keys))


def svg_keys(model: Model, sheet: Page | DiagramSheet) -> dict[Id[Document] | None, str]:
    """The SVG key of `sheet` per showing document (`None` with none): the first keeps the sheet's own, as each prints its own pages."""
    if isinstance(sheet, DiagramSheet):
        keeps = (d for d in documents(model) if PageKind.BLOCK_DIAGRAM in document_page_kinds(model, d))
        shown = [d for d in keeps if (sheet.reading,) == document_reading(model, d)]
        base = diagram_sheet_key(sheet)
    else:
        shown = [d for d in (set_printers(model).get(sheet.drawing_set),) if d]
        base = render_id(sheet.id)
    first, *later = shown or [None]
    return {first: base} | {d: f"{base}:{render_id(d)}" for d in later if d}


def pdf_page(model: Model, document: Id[Document] | None, sheet: Page | DiagramSheet) -> int:
    """The number `sheet` prints in the PDF of `document`, the cover being 1; under `None` a diagram sheet's is its first reader's.

    A diagram sheet is its reading's number after the front pages; a drawing page is its place among
    the document's drawn pages. A SYSTEM document's diagram sheets come before its harness pages.
    """
    if isinstance(sheet, DiagramSheet):
        document = document or next(iter(svg_keys(model, sheet)))
        return sheet.number if document is None else _kind_offset(model, document, PageKind.BLOCK_DIAGRAM) + sheet.number
    places = _places_of(model)
    return places.get((document, sheet.id)) or places[None, sheet.id]


def page_reference_text(model: Model, document: Id[Document] | None, page: Page | DiagramSheet) -> str:
    """`p3`: the page named alone, the text of a destination and of a finding about a whole page."""
    return position_text(reference_text_of(model), pdf_page(model, document, page), None)


def position_at(model: Model, document: Id[Document] | None, own_page: Page, partner_page: Page, cell: FrameCell) -> str:
    """The printed position of frame `cell` on `partner_page`, as a reader of `own_page` sees it.

    The cell alone on the same page, else `p<n>:<cell>`: a reference into another PDF prints no position.
    It is the one place a partner's position is printed; a reference marker and a copied terminal's where-text
    both call it. Compare a drawn text with this value by recomputing it, never by parsing the printed text.
    """
    rows = sheet_format_of(model, partner_page.sheet_format).frame_rows
    labels = cell_labels(frame_form_of(model), rows, cell.column, cell.row)
    pages = (pdf_page(model, document, own_page), pdf_page(model, document, partner_page))
    return partner_position_text(reference_text_of(model), *pages, labels)


def position_room(model: Model, digits: int, frame: tuple[int, int], digit: str) -> str:
    """The widest text `position_at` can print before the pages exist: `digits` page digits and the highest `frame` cell, every one `digit`.

    It builds through `partner_position_text`, as `position_at` does. Layout sizes a where-text with it.
    """
    columns, rows = frame
    labels = cell_labels(frame_form_of(model), rows, int(digit * len(str(columns))), row_letter(rows - 1))
    return partner_position_text(reference_text_of(model), 0, int(digit * digits), labels)
