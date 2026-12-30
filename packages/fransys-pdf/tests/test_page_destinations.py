"""Each schematic page carries a named destination that lands on that page (OVERVIEW O21).

The destination is read back from the compiled PDF with pypdfium2, so the check does not trust
the Typst source. The cover is page 0; the schematic pages follow in source order.
"""

import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_raw
import pytest
from _build import compile_pdf as _compile
from _build import document, drawing_set, layout_page, location, model, unit
from _model_build_cover import CABINET_PAGES

from fransys_model.derive import page_nav, page_reference_text


def _fixture():
    c1 = location("C1", "First cabinet")
    c2 = location("C2", "Second cabinet")
    u = unit("u1", name="pump-cabinet")
    ds1 = drawing_set("ds1", location=c1, unit=u, number=1)
    ds2 = drawing_set("ds2", location=c2, unit=u, number=2)
    pages = (
        layout_page("a1", drawing_set=ds1, number=1),
        layout_page("a2", drawing_set=ds1, number=2),
        layout_page("b1", drawing_set=ds2, number=1),
        layout_page("b2", drawing_set=ds2, number=2),
    )
    doc = document(
        "d1",
        pages=CABINET_PAGES,
        subject=u,
        cover="# Cover",
        notes=None,
    )
    return model(c1, c2, u, ds1, ds2, *pages, doc), doc, pages


def _page_index_of(pdf: pdfium.PdfDocument, name: str) -> int | None:
    dest = pdfium_raw.FPDF_GetNamedDestByName(pdf.raw, name.encode("utf-8"))
    if not dest:
        return None
    return int(pdfium_raw.FPDFDest_GetDestPageIndex(pdf.raw, dest))


def _assert_destinations(compiled: bytes, expected: dict[str, int]) -> None:
    pdf = pdfium.PdfDocument(compiled)
    assert len(pdf) == 2 + len(expected)  # the cover, one page per schematic page, then the sheet index
    for name, index in expected.items():
        assert _page_index_of(pdf, name) == index, name


def test_each_schematic_page_is_a_destination_on_its_own_page():
    m, doc, pages = _fixture()
    expected = {page_reference_text(m, None, page): 1 + i for i, page in enumerate(pages)}
    assert set(expected) == {"p2", "p3", "p4", "p5"}  # the label is the physical page, the cover being 1
    _assert_destinations(_compile(m, doc, pages), expected)


def test_a_swapped_label_fails_the_destination_check(monkeypatch):
    m, doc, pages = _fixture()
    expected = {page_reference_text(m, None, page): 1 + i for i, page in enumerate(pages)}
    first, second = pages[0], pages[1]
    swapped = {first.id: page_reference_text(m, None, second), second.id: page_reference_text(m, None, first)}
    monkeypatch.setattr(
        page_nav,
        "page_reference_text",
        lambda model, document, page: swapped.get(page.id, page_reference_text(model, document, page)),
    )
    compiled = _compile(m, doc, pages)
    with pytest.raises(AssertionError):
        _assert_destinations(compiled, expected)
