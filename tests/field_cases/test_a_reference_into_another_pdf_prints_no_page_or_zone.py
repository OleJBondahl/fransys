"""Field case: a contact block in a field document prints where its coil is in the cabinet's PDF.
The bug: its where-line is a page and zone of a PDF the reader does not hold, `+CAB p2:6B`."""

import re
import tempfile
from pathlib import Path

import fransys as fr
import pypdfium2
import pytest
from _field_designs import fc_design
from _model_build_cover import CABINET_PAGES
from fransys.colours import BU

_WIRE = (BU, 0.5)
_FAR_PAGE = re.compile(r"\+(CAB|FLD) p\d+")


def _field_pdf_text() -> str:
    """The text of the field document's PDF."""
    d = fc_design("Docs", location="CAB", date="2026-10-15")
    cab, fld = d.location("CAB", "Cabinet"), d.location("FLD", "Field")
    psu, q = d.device("T1", "DEMO-PSU-24"), d.device("Q1", "DEMO-CTR-3P-NC")
    block = d.device(None, "DEMO-CTR-BLOCK-1NO1NC", name="blk", parent=q, location=fld)
    lamp = d.device("P1", "DEMO-LAMP-24", location=fld)
    fr.series(getattr(psu.output, "+"), q.coil.A1, wire=_WIRE)
    fr.series(getattr(psu.output, "-"), q.coil.A2, wire=_WIRE)
    fr.series(getattr(psu.output, "+"), q.aux[13], wire=_WIRE)
    fr.series(q.aux[14], lamp.lamp[1], wire=_WIRE)
    fr.series(getattr(psu.output, "-"), lamp.lamp[2], wire=_WIRE)
    fr.series(lamp.lamp[1], block.make[53], wire=_WIRE)
    fr.series(block.make[54], lamp.lamp[2], wire=_WIRE)
    root = Path(tempfile.mkdtemp())
    (root / "cover.md").write_text("# Docs\n", encoding="utf-8")
    places = {"cab": cab, "fld": fld}
    documents = [fr.document(name, place, pages=CABINET_PAGES, cover=root / "cover.md") for name, place in places.items()]
    fr.write(fr.build(d, *documents), root / "out")
    (path,) = (root / "out").glob("fld.pdf")
    pdf = pypdfium2.PdfDocument(path)
    return "\n".join(str(page.get_textpage().get_text_range()) for page in pdf)


@pytest.fixture(scope="module")
def text() -> str:
    return _field_pdf_text()


def test_the_field_document_still_draws_the_contact_block_under_its_tag(text: str) -> None:
    assert "-Q1" in text


def test_no_reference_into_another_pdf_holds_a_page_or_zone(text: str) -> None:
    assert _FAR_PAGE.search(text) is None


# TEXT_HIDES_TEXT: a falling stock of this design's builds, KI-1133 (R2647, TEXT-WIRE P0).
