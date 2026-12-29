"""The PAGE_INDEX page: every Page cell equals the PDF page its sheet is on (SI3, SI4)."""

import fransys_render
import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_raw
import typst
from _build import document, drawing_set, layout_page, location, model, source, unit
from _model_build_cover import CABINET_PAGES

from electrical_symbols import LIBRARY, font_dir
from fransys_model.derive import document_sheets_of, page_index_rows
from fransys_model.kernel import render_id
from fransys_model.vocab import PageKind

_SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"><rect width="10" height="10"/></svg>'
_NOTES = "\n\n".join(f"Paragraph {i}. " + "A long note sentence. " * 60 for i in range(100))


def _fixture(notes: str | None):
    c1 = location("C1", "First cabinet")
    u = unit("u1", name="pump-cabinet")
    ds1 = drawing_set("ds1", location=c1, unit=u, number=1)
    pages = tuple(layout_page(f"a{i}", drawing_set=ds1, number=i) for i in range(1, 4))
    doc = document(
        "d1",
        pages=CABINET_PAGES,
        subject=u,
        cover="# Cover",
        notes=notes,
    )
    return model(c1, u, ds1, *pages, doc), doc, pages


def _compile(m, doc, pages) -> pdfium.PdfDocument:
    svgs = {render_id(page.id): _SVG for page in pages}
    compiler = typst.Compiler(font_paths=[font_dir()], ignore_system_fonts=True)
    compiled = compiler.compile(input=source(m, doc.id, svgs, fransys_render.sheets(document_sheets_of(m, ()), LIBRARY), diagrams=()).encode("utf-8"))
    assert isinstance(compiled, bytes)
    return pdfium.PdfDocument(compiled)


def _destination_page(pdf: pdfium.PdfDocument, name: str) -> int:
    dest = pdfium_raw.FPDF_GetNamedDestByName(pdf.raw, name.encode("utf-8"))
    return int(pdfium_raw.FPDFDest_GetDestPageIndex(pdf.raw, dest)) + 1


def _page_cells(pdf: pdfium.PdfDocument) -> list[int]:
    """The Page cell of each row, read from the index page's text after its `Title Page`."""
    for index in range(len(pdf)):
        text = pdf[index].get_textpage().get_text_bounded()
        if "Title Page\r\n" in text:
            rows = text.rsplit("Title Page\r\n", 1)[1].splitlines()
            return [int(row.split()[-1]) for row in rows]
    message = "no index page"
    raise AssertionError(message)


def test_every_page_cell_is_the_page_its_sheet_is_on_when_notes_overflow():
    m, doc, pages = _fixture(_NOTES)
    pdf = _compile(m, doc, pages)
    rows = page_index_rows(m, doc.id, (PageKind.SCHEMATIC,), ())
    expected = [_destination_page(pdf, row.destination) for row in rows]
    assert len(pdf) > 10  # the notes overflow comes after the drawings, so it moves none of them
    assert expected == [2, 3, 4]  # the cover is page 1, the drawings follow it
    assert [row.page for row in rows] == expected  # the cell is `pdf_page`
    assert _page_cells(pdf) == expected  # and the compiled PDF puts each sheet there
    for page_number in expected:
        frame = pdf[page_number - 1].get_textpage().get_text_bounded()
        assert str(page_number) in frame.split()  # the title block's page cell


def test_the_same_model_gives_the_same_bytes_twice():
    m, doc, pages = _fixture("Short notes.")
    svgs = {render_id(page.id): _SVG for page in pages}
    assert source(m, doc.id, svgs, fransys_render.sheets(document_sheets_of(m, ()), LIBRARY), diagrams=()) == source(
        m, doc.id, svgs, fransys_render.sheets(document_sheets_of(m, ()), LIBRARY), diagrams=()
    )


def _index_page(pdf: pdfium.PdfDocument) -> int:
    for index in range(len(pdf)):
        if "Title Page\r\n" in pdf[index].get_textpage().get_text_bounded():
            return index
    message = "no index page"
    raise AssertionError(message)


def test_every_cell_of_a_row_links_to_its_sheets_page():
    m, doc, pages = _fixture(_NOTES)
    pdf = _compile(m, doc, pages)
    rows = page_index_rows(m, doc.id, (PageKind.SCHEMATIC,), ())
    page = pdf[_index_page(pdf)]
    targets = []
    for n in range(pdfium_raw.FPDFPage_GetAnnotCount(page.raw)):
        annot = pdfium_raw.FPDFPage_GetAnnot(page.raw, n)
        if pdfium_raw.FPDFAnnot_GetSubtype(annot) == pdfium_raw.FPDF_ANNOT_LINK:
            dest = pdfium_raw.FPDFLink_GetDest(pdf.raw, pdfium_raw.FPDFAnnot_GetLink(annot))
            targets.append(pdfium_raw.FPDFDest_GetDestPageIndex(pdf.raw, dest) + 1)
        pdfium_raw.FPDFPage_CloseAnnot(annot)
    expected = [_destination_page(pdf, row.destination) for row in rows]
    assert sorted(targets) == sorted(expected * 2)


def test_the_index_page_background_carries_the_printed_titles_and_no_other_page_does():
    m, doc, _ = _fixture(None)
    listing = document_sheets_of(m, ())[doc.id]
    backgrounds = fransys_render.sheets(document_sheets_of(m, ()), LIBRARY)
    index = next(p for p in listing.pages if p.kind is PageKind.PAGE_INDEX)
    assert index.index
    assert backgrounds[index.key].index_titles == tuple(row.title for row in index.index)
    others = [backgrounds[p.key] for p in listing.pages if p.kind is not PageKind.PAGE_INDEX]
    assert others
    assert all(b.index_titles == () for b in others)
