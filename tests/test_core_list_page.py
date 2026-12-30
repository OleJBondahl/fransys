"""CORE-LIST: the system document's core list page follows its scope and fits the compiled page (PCP-2)."""

import fransys as fr
import pypdfium2
from _field_shared import relay_cab
from _model_build_cover import SYSTEM_PAGES, system_document, unit_document
from fransys.colours import RD
from fransys_pdf._lists import document_core_rows

from fransys_model.derive import document_row, list_pdf_columns
from fransys_model.vocab.tables import documents

_CABLES = 30  # more cables than one page holds, so the list runs onto a second page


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
    written = fr.write(fr.build(d, fr.document("system", None, pages=SYSTEM_PAGES, cover=root / "cover.md")), root)
    (pdf,) = [p for p in written if p.suffix == ".pdf"]
    return pdf


def test_the_core_list_scopes_to_the_cables_its_document_draws():
    """A unit's cable is in the unit document's core list, not the system's. Can-fail: rows over every cable list `-W1` in both."""
    d = fr.design("demo_parts")
    d.project(title="Demo plant", number="P-1", customer="Demo Co", revision=1, author="OJB")
    d.revision(1, date="2026-01-01", text="first", created="AB")
    d.add(relay_cab, "U1", location=d.location("CAB", "Cabinet"))
    model = fr.build(d, unit_document("demo-cab"), system_document()).model
    by_name = {doc.name: document_row(model, i) for i, doc in documents(model).items()}
    assert document_core_rows(model, by_name["system"]) == ()
    assert [(r.cable, r.core) for r in document_core_rows(model, by_name["demo-cab"])] == [("-W1", 1), ("-W1", 2)]


def test_the_compiled_core_list_keeps_every_cable_and_its_ink_in_the_page(tmp_path):
    """Every cable and spare prints, no glyph leaves the page. Can-fail: `_WIDE["cores"] = ()` leaves Note off the box's right edge."""
    with pypdfium2.PdfDocument(_many_cables(tmp_path)) as document:
        pages = [p for p in document if "Type" in p.get_textpage().get_text_range()]
        assert len(pages) == 2
        text = "".join(p.get_textpage().get_text_range() for p in pages)
        assert all(f"-W{n + 1}" in text.split() for n in range(_CABLES))
        assert text.count("spare") == _CABLES
        for page in pages:
            width, height = page.get_size()
            boxes = [page.get_textpage().get_charbox(i) for i in range(page.get_textpage().count_chars())]
            note = page.get_textpage().get_text_range().find("Note")
            assert page.get_textpage().get_charbox(note)[0] > 0.8 * width  # the `1fr` end columns push Note to the box's right edge
            assert all(0 <= x0 <= x1 <= width and 0 <= y0 <= y1 <= height for x0, y0, x1, y1 in boxes)


def test_a_spare_end_and_a_wired_end_on_one_device_print_the_same_device():
    """One function names both. Can-fail: a spare end named by `port_designation` drops the `+CAB` of the wired end."""
    d = fr.design("demo_parts")
    d.project(title="Demo plant", number="P-1", customer="Demo Co", revision=1, author="OJB")
    d.revision(1, date="2026-01-01", text="first", created="AB")
    lamp = d.device("H1", "DEMO-PSU-24-PE", location=d.location("CAB", "Cabinet"))
    cable = d.cable("W1", "DEMO-CBL-4G1.5", length_m=5)
    cable.core(1, lamp.input.L, d.device("H2", "DEMO-PSU-24-PE").input.L)
    cable.spare(2, at=lamp.input.N)
    model = fr.build(d, system_document()).model
    (name,) = [document_row(model, i) for i in documents(model)]
    wired, spare = document_core_rows(model, name)
    (at_lamp,) = [end for end in (wired.end_a, wired.end_b) if "H1" in end]
    assert at_lamp == spare.end_a
    assert "CAB" in spare.end_a


def test_the_type_column_names_the_product_and_a_harness_wire_its_colour_and_size():
    """Type per product, and the PDF's columns. Can-fail: no GNYE test prints `4x1.5` for the `G` set."""
    d = fr.design("demo_parts")
    d.project(title="Demo plant", number="P-1", customer="Demo Co", revision=1, author="OJB")
    d.revision(1, date="2026-01-01", text="first", created="AB")
    lamp, other = (d.device(n, "DEMO-PSU-24-PE") for n in ("H1", "H2"))
    d.cable("W1", "DEMO-CBL-4G1.5", length_m=5).core(1, lamp.input.L, other.input.L)
    d.cable("W2", "DEMO-CBL-3X0.34", length_m=5).core(1, lamp.input.N, other.input.N)
    harness = d.harness("W3")
    a, b = (d.device(n, "DEMO-PLUG-8", parent=harness) for n in ("P1", "P2"))
    fr.series(a.x1[1], b.x1[1], wire=(RD, 0.5))
    model = fr.build(d, system_document()).model
    (name,) = [document_row(model, i) for i in documents(model)]
    *cores, wire = document_core_rows(model, name)
    assert [r.type for r in cores] == ["4G1.5", "3x0.34"]
    assert (wire.cable, wire.core, wire.type) == ("-W3", None, "RD 0.5 mm²")
    assert list_pdf_columns(model, "cores") == ("cable", "type", "core", "pair", "end_a", "pin_a", "end_b", "pin_b", "note")


def _compiled_core_pages(root, d):
    (root / "cover.md").write_text("# System\n", encoding="utf-8")
    written = fr.write(fr.build(d, fr.document("system", None, pages=SYSTEM_PAGES, cover=root / "cover.md")), root)
    (pdf,) = [p for p in written if p.suffix == ".pdf"]
    with pypdfium2.PdfDocument(pdf) as document:
        return [t for p in document if "Type" in (t := p.get_textpage().get_text_range())]


def test_a_run_longer_than_a_page_is_cut_into_pieces_that_each_name_it(tmp_path):
    """64 wires of one harness. Can-fail: no pieces leaves one cell naming `-W1` on one page only."""
    d = fr.design("demo_parts")
    d.project(title="Demo plant", number="P-1", customer="Demo Co", revision=1, author="OJB")
    d.revision(1, date="2026-01-01", text="first", created="AB")
    harness = d.harness("W1")
    plugs = [d.device(f"P{n}", "DEMO-PLUG-8", parent=harness) for n in range(1, 17)]
    for a, b in zip(plugs[:8], plugs[8:], strict=True):
        for pin in range(1, 9):
            fr.series(a.x1[pin], b.x1[pin], wire=(RD, 0.5))
    pages = _compiled_core_pages(tmp_path, d)
    assert len(pages) >= 2
    assert all("-W1" in page.split() for page in pages)
    assert sum(page.split().count("-W1") for page in pages) == 2  # 64 wires in pieces of 40


def test_two_cables_print_one_table_with_one_header_and_each_designation_once(tmp_path):
    """Can-fail: a table per cable repeats the header; an unmerged cell repeats the designation."""
    d = fr.design("demo_parts")
    d.project(title="Demo plant", number="P-1", customer="Demo Co", revision=1, author="OJB")
    d.revision(1, date="2026-01-01", text="first", created="AB")
    for name in ("W1", "W2"):
        cable = d.cable(name, "DEMO-CBL-4G1.5", length_m=5)
        cable.core(1, *(d.device(f"H{name}{n}", "DEMO-PSU-24-PE").input.L for n in "AB"))
        cable.spare()
    (page,) = _compiled_core_pages(tmp_path, d)
    assert [page.split().count(word) for word in ("Designation", "-W1", "-W2")] == [1, 1, 1]


def test_two_cables_of_one_designation_stay_two_cells(tmp_path):
    """`-W1` in two instances of one unit, listed by their location. Can-fail: a reading in each cable's own unit prints `-W1` twice."""
    d = fr.design("demo_parts")
    d.project(title="Demo plant", number="P-1", customer="Demo Co", revision=1, author="OJB")
    d.revision(1, date="2026-01-01", text="first", created="AB")
    cab = d.location("CAB", "Cabinet")
    for name in ("U1", "U2"):
        d.add(relay_cab, name, location=cab)
    (tmp_path / "cover.md").write_text("# Cabinet\n", encoding="utf-8")
    document = fr.document("CAB", cab, pages=(fr.PageKind.COVER, fr.PageKind.CORE_LIST), cover=tmp_path / "cover.md")
    (pdf,) = [p for p in fr.write(fr.build(d, document), tmp_path) if p.suffix == ".pdf"]
    with pypdfium2.PdfDocument(pdf) as compiled:
        words = [w for p in compiled for w in p.get_textpage().get_text_range().split()]
        assert [words.count(name) for name in ("-U1-W1", "-U2-W1", "-W1")] == [1, 1, 0]
