"""Field case: a SYSTEM document whose cable blocks flow over two pages.
The bug: the page index left out the cable pages, so a document with one drawing and a cable page printed no index.
Fixed by R5575: a row for the cable pages, its number printed by Typst from their label."""

import re

import fransys as fr
import pypdfium2 as pdfium
import pytest
from _model_build_cover import SYSTEM_PAGES


@pytest.fixture(scope="module")
def pdf_pages(tmp_path_factory: pytest.TempPathFactory) -> list[str]:
    root = tmp_path_factory.mktemp("cable_index")
    cover = root / "cover.md"
    cover.write_text("# Cover\n")
    d = fr.design("demo_parts")
    d.project(title="Plant", number="P-1", customer="C", author="A", revision=1)
    d.revision(1, date="2026-12-01", text="first", created="AB")
    field = d.location("F1", "Field")
    for p in range(4):
        a, b = d.device(f"A{p}", "DEMO-IO-CLAMPS", location=field), d.device(f"B{p}", "DEMO-IO-CLAMPS", location=field)
        # one cable per pin: twenty on one pin would be twenty names on one wire
        pins = [(c, n) for c, count in (("x1", 8), ("x2", 8), ("x4", 4)) for n in range(1, count + 1)]
        for k, (c, n) in enumerate(pins):
            d.cable(f"W{p * 20 + k + 1}", "DEMO-CBL-3X0.34", location=field).core(1, getattr(a, c)[n], getattr(b, c)[n])
    fr.write(fr.build(d, fr.document("system", None, pages=SYSTEM_PAGES, cover=cover)), root)
    pdf = pdfium.PdfDocument(next(root.glob("*.pdf")))
    return [pdf[i].get_textpage().get_text_bounded() for i in range(len(pdf))]


def test_the_cable_pages_index_number_is_the_pdf_page_where_they_start(pdf_pages: list[str]) -> None:
    cable = [n for n, text in enumerate(pdf_pages, 1) if "DEMO-CBL-3X0.34, " in text]
    assert len(cable) > 1  # the blocks flow over two pages
    index = next(t for t in pdf_pages if "Title Page" in t).replace("\r", "")
    assert [int(n) for n in re.findall(r"^Harness drawing (\d+)$", index, re.MULTILINE)] == [cable[0]]
