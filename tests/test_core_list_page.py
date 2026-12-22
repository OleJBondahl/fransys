"""CORE-LIST: the system document's core list page follows its scope and fits the compiled page (PCP-2)."""

import fransys as fr
import pypdfium2
from _field_shared import relay_cab
from _model_build_cover import system_document, unit_document
from fransys_pdf._lists import document_core_rows

from fransys_model.derive import document_row
from fransys_model.vocab import DocumentPreset
from fransys_model.vocab.tables import documents

_CABLES = 12  # more cables than one page holds, so the list runs onto a second page


def _many_cables(root):
    (root / "cover.md").write_text("# System\n", encoding="utf-8")
    d = fr.design("demo_parts")
    d.project(title="Demo plant", number="P-1", customer="Demo Co", revision=1, author="OJB")
    d.revision(1, date="2026-01-01", text="first", created="AB")
    strip = d.terminal_strip("X1", "DEMO-TB-2.5", 4 * _CABLES)
    for n in range(_CABLES):
        cable = d.cable(f"W{n + 1}", "DEMO-CBL-4G1.5", length_m=5)
        cable.core(1, strip[4 * n + 1], d.device(f"H{n + 1}", "DEMO-PSU-24-PE").input.L)
        cable.spare(2, at=strip[4 * n + 2])
    written = fr.write(fr.build(d, fr.document(DocumentPreset.SYSTEM, None, cover=root / "cover.md")), root)
    (pdf,) = [p for p in written if p.suffix == ".pdf"]
    return pdf


def test_the_core_list_scopes_to_the_cables_its_document_draws():
    """A unit's cable is in the unit document's core list, not the system's. Can-fail: rows over every cable list `-W1` in both."""
    d = fr.design("demo_parts")
    d.project(title="Demo plant", number="P-1", customer="Demo Co", revision=1, author="OJB")
    d.revision(1, date="2026-01-01", text="first", created="AB")
    d.add(relay_cab, "U1", location=d.location("CAB", "Cabinet"))
    model = fr.build(d, unit_document("demo-cab"), system_document()).model
    by_preset = {doc.preset: document_row(model, i) for i, doc in documents(model).items()}
    assert document_core_rows(model, by_preset[DocumentPreset.SYSTEM]) == ()
    assert [(r.cable, r.core) for r in document_core_rows(model, by_preset[DocumentPreset.CABINET_SCHEMATIC])] == [("-W1", 1), ("-W1", 2)]


def test_the_compiled_core_list_keeps_every_cable_and_its_ink_in_the_page(tmp_path):
    """Every cable and spare prints, no glyph leaves the page. Can-fail: `_WIDE["cores"] = ()` leaves Note off the box's right edge."""
    with pypdfium2.PdfDocument(_many_cables(tmp_path)) as document:
        pages = [p for p in document if "Colour" in p.get_textpage().get_text_range()]
        assert len(pages) == 2
        text = "".join(p.get_textpage().get_text_range() for p in pages)
        assert all(f"-W{n + 1}\r\n" in text for n in range(_CABLES))
        assert text.count("spare") == _CABLES
        for page in pages:
            width, height = page.get_size()
            boxes = [page.get_textpage().get_charbox(i) for i in range(page.get_textpage().count_chars())]
            note = page.get_textpage().get_text_range().find("Note")
            assert page.get_textpage().get_charbox(note)[0] > 0.8 * width  # the `1fr` end columns push Note to the box's right edge
            assert all(0 <= x0 <= x1 <= width and 0 <= y0 <= y1 <= height for x0, y0, x1, y1 in boxes)
