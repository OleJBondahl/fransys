"""`document_page_kinds`: the document's pages, NOTES dropped without
notes text (`document_page_kinds` was the scaffold's until this part)."""

from _build import document, location, model
from _model_build_cover import CABINET_PAGES, SYSTEM_PAGES

from fransys_model.derive import document_page_kinds
from fransys_model.vocab import PageKind

K = PageKind


def test_default_pages_with_notes_text():
    c1 = location("C1", "Demo cabinet")
    doc = document(
        "d1",
        pages=CABINET_PAGES,
        subject=c1,
        cover="# Cover",
        notes="Some notes.",
    )
    m = model(c1, doc)
    assert document_page_kinds(m, doc.id) == (
        K.COVER,
        K.SCHEMATIC,
        K.NOTES,
        K.PAGE_INDEX,
        K.PLC_LIST,
        K.TERMINAL_LIST,
        K.CONNECTOR_LIST,
        K.PARTS_LIST,
    )


def test_notes_dropped_when_there_is_no_notes_text():
    c1 = location("C1", "Demo cabinet")
    doc = document("d1", pages=CABINET_PAGES, subject=c1, cover="# Cover", notes=None)
    m = model(c1, doc)
    assert K.NOTES not in document_page_kinds(m, doc.id)


def test_every_page_list_keeps_the_page_index():
    for pages in (CABINET_PAGES, SYSTEM_PAGES):
        c1 = None if pages is SYSTEM_PAGES else location("C1", "Demo cabinet")
        doc = document("d1", pages=pages, subject=c1, cover="# Cover", notes="n")
        assert K.PAGE_INDEX in document_page_kinds(model(*[r for r in (c1, doc) if r is not None]), doc.id), pages
