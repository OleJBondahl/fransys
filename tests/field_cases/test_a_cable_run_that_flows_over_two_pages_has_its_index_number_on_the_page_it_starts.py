"""Field case: a SYSTEM document with two cable parts, the first run flowing over two pages.
The bug: the page index left out the cable pages, so a document with one drawing and a cable page printed no index.
Fixed by R5575: one row per cable run, its number printed by Typst from the run's label."""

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
    for p in range(6):
        a, b = d.device(f"A{p}", "DEMO-IO-2X", location=field), d.device(f"B{p}", "DEMO-IO-2X", location=field)
        for k in range(20):
            d.cable(f"W{p * 20 + k + 1}", "DEMO-CBL-3X0.34", location=field).core(1, a.x1[1], b.x1[1])
    a, b = d.device("AZ", "DEMO-IO-2X", location=field), d.device("BZ", "DEMO-IO-2X", location=field)
    d.cable("WZ", "DEMO-CBL-8G0.75", location=field).core(1, a.x2[1], b.x2[1])
    fr.write(fr.build(d, fr.document("system", None, pages=SYSTEM_PAGES, cover=cover)), root)
    pdf = pdfium.PdfDocument(next(root.glob("*.pdf")))
    return [pdf[i].get_textpage().get_text_bounded() for i in range(len(pdf))]


def _start_page(pages: list[str], mpn: str) -> int:
    """The 1-based PDF page where the run of `mpn` starts: its heading without `(cont.)`."""
    heading = re.compile(rf"^{re.escape(mpn)}, .*(?<!\(cont\.\))$", re.MULTILINE)
    return next(i + 1 for i, text in enumerate(pages) if heading.search(text.replace("\r", "")))


def test_each_cable_run_index_number_is_the_pdf_page_where_the_run_starts(pdf_pages: list[str]) -> None:
    first, second = _start_page(pdf_pages, "DEMO-CBL-3X0.34"), _start_page(pdf_pages, "DEMO-CBL-8G0.75")
    assert second == first + 2  # the first run flows over two pages
    index = next(t for t in pdf_pages if "Title Page" in t).replace("\r", "")
    cells = {m.group(1): int(m.group(2)) for m in re.finditer(r"^(DEMO-CBL-\S+) (\d+)$", index, re.MULTILINE)}
    assert cells == {"DEMO-CBL-3X0.34": first, "DEMO-CBL-8G0.75": second}
