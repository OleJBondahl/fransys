"""Field case: a unit document whose pages are only a block diagram writes its PDF.
The bug (R7337): the title-block check looked up the document's own sheet, which none of its pages used, so `fr.write` raised KeyError."""

from typing import Any, NamedTuple
lazy from pathlib import Path

import fransys as fr
import pypdfium2
from _field_designs import fc_design, written_pdf
from _model_build_cover import subject_name


class _Open(NamedTuple):
    pass


@fr.unit("demo-unit", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _unit(u: Any) -> _Open:
    a, b = (u.device(tag, "DEMO-CONN-2P") for tag in ("P1", "P2"))
    u.cable("W1", "DEMO-CBL-4G1.5", length_m=2).core(1, a.x1[2], b.x1[1])
    return _Open()


def test_a_unit_document_of_only_a_block_diagram_writes_its_pdf(tmp_path: Path) -> None:
    d = fc_design("Demo plant")
    d.add(_unit, "U1", location=None)
    document = fr.document(subject_name("demo-unit"), "demo-unit", pages=(fr.PageKind.BLOCK_DIAGRAM,))
    pages = pypdfium2.PdfDocument(written_pdf(fr.build(d, document), tmp_path))
    assert len(pages) == 1
    assert "-W1" in pages[0].get_textpage().get_text_range()
