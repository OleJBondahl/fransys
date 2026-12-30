"""`derive.sheets` and the one page number each sheet prints: `pdf_page`, label `p<n>` (PAGES-INDEX P1)."""

from dataclasses import replace
from typing import TYPE_CHECKING

from _model_build_cover import CABINET_PAGES, SYSTEM_PAGES
from derive_helpers import numbered_drawing_set
from derive_helpers import numbered_page as _page
from plant import Plant

from fransys_model.derive import DiagramSheet, page_index_rows, page_reference_text, page_title_forms, pdf_page
from fransys_model.derive.page_destination import sheet_title_text
from fransys_model.derive.sheets import sheets
from fransys_model.kernel import Id, make_id
from fransys_model.layout import front_pages_records
from fransys_model.vocab import Document, PageKind
lazy from fransys_model.vocab.core import Unit

if TYPE_CHECKING:
    from fransys_model.layout import DrawingSet

_PLANT = Plant()
_UNIT = _PLANT.unit("u", name="u")


def _set(number: int) -> DrawingSet:
    return numbered_drawing_set(_UNIT, number)


def _diagram(number: int, unit: Id[Unit] | None) -> DiagramSheet:
    return DiagramSheet(reading=unit, number=number)


def _document(pages: tuple[PageKind, ...], unit: Id[Unit] | None, name: str = "") -> Document:
    key = ("document", "system" if pages is SYSTEM_PAGES else "cabinet_schematic", *([name] if name else []))
    return Document(
        id=make_id(Document, key), key=key, name=key[-1], pages=pages,
        location=None, cover="c", notes=None, unit=unit,
    )  # fmt: skip


def _fixture():
    s1, s2 = _set(1), _set(2)
    pages = (_page(s1, 1), _page(s1, 2), _page(s2, 3))
    diagrams = (_diagram(2, _UNIT), _diagram(1, _UNIT), _diagram(1, None))
    plant = Plant()
    plant.add(*_PLANT.records, s1, s2, *pages)
    documents = (_document(CABINET_PAGES, _UNIT), _document(SYSTEM_PAGES, None))
    plant.add(*documents, *front_pages_records({record.id: 1 for record in documents}, {record.id: 0 for record in documents}))
    return plant.model(), pages, diagrams


def test_diagram_sheets_come_first_then_pages_and_each_prints_its_form() -> None:
    model, pages, diagrams = _fixture()
    record = _document(CABINET_PAGES, _UNIT)
    kinds = (PageKind.BLOCK_DIAGRAM, PageKind.SCHEMATIC)
    found = sheets(model, record.id, kinds, diagrams)
    assert found == (diagrams[1], diagrams[0], *pages)
    numbers = [pdf_page(model, None, s) for s in found]
    assert numbers[2:] == [2, 3, 4]  # the cover is 1, the pages follow it in order
    assert pdf_page(model, None, diagrams[2]) == 2  # the absolute diagram sheet is the SYSTEM document's, after its cover
    assert [page_reference_text(model, None, s) for s in found] == [f"p{n}" for n in numbers]
    assert sheet_title_text(model, None, found[4], "Pump 1") == "4: Pump 1"
    assert sheet_title_text(model, None, found[4], "") == "4"


def test_a_dropped_kind_contributes_no_sheet_and_system_reads_the_absolute_diagram() -> None:
    model, pages, diagrams = _fixture()
    unit_doc = _document(CABINET_PAGES, _UNIT)
    assert sheets(model, unit_doc.id, (PageKind.SCHEMATIC,), diagrams) == pages
    assert sheets(model, unit_doc.id, (PageKind.BLOCK_DIAGRAM,), diagrams) == diagrams[1::-1]
    system = _document(SYSTEM_PAGES, None)
    assert sheets(model, system.id, (PageKind.BLOCK_DIAGRAM, PageKind.SCHEMATIC), diagrams) == (diagrams[2],)


def test_the_index_rows_list_diagram_sheets_first_and_none_for_fewer_than_two_sheets() -> None:
    model, pages, diagrams = _fixture()
    record = _document(CABINET_PAGES, _UNIT)
    both = (PageKind.BLOCK_DIAGRAM, PageKind.SCHEMATIC)
    rows = page_index_rows(model, record.id, both, diagrams)
    assert [(r.title, r.destination) for r in rows[:2]] == [("Block diagram", f"p{rows[0].page}"), ("Block diagram", f"p{rows[1].page}")]
    assert (rows[2].title, rows[2].page, rows[2].destination) == (page_title_forms(model, pages[0])[0], 2, "p2")
    assert [r.page for r in rows[2:]] == [2, 3, 4]
    system = _document(SYSTEM_PAGES, None)
    assert page_index_rows(model, system.id, both, diagrams) == ()  # one diagram sheet, no pages: one sheet


def test_a_system_document_numbers_its_cover_then_diagram_sheets_then_schematic_pages() -> None:
    """Kind order: the cover is p1, the two diagram sheets p2 and p3, the two drawn pages p4 and p5, with no label twice."""
    top = replace(_set(1), unit=None)
    pages = (_page(top, 1), _page(top, 2))
    system = _document(SYSTEM_PAGES, None)
    plant = Plant()
    plant.add(top, *pages, system, *front_pages_records({system.id: 1}, {system.id: 2}))
    model = plant.model()
    diagrams = (_diagram(1, None), _diagram(2, None))
    numbers = [pdf_page(model, None, s) for s in (*diagrams, *pages)]
    assert numbers == [2, 3, 4, 5]


def test_a_diagram_sheet_is_numbered_from_the_front_count_alone_before_the_diagram_count_is_written() -> None:
    """R4512: the diagram layout prints cut-marker pages before the diagram count exists."""
    top = replace(_set(1), unit=None)
    system = _document(SYSTEM_PAGES, None)
    plant = Plant()
    plant.add(top, _page(top, 1), system, *front_pages_records({system.id: 1}))
    assert [pdf_page(plant.model(), None, _diagram(n, None)) for n in (1, 2)] == [2, 3]


def test_a_system_document_with_a_unit_reads_its_unit_and_not_the_absolute_sheets() -> None:
    """PAGE-NUMBER: the absolute sheet prints the page of the document that reads it; a SYSTEM document with a unit reads its unit."""
    with_unit = _document(SYSTEM_PAGES, _UNIT, "a")
    system = _document(SYSTEM_PAGES, None, "z")
    plant = Plant()
    plant.add(*_PLANT.records, with_unit, system, *front_pages_records({with_unit.id: 1, system.id: 3}, {with_unit.id: 1, system.id: 1}))
    model = plant.model()
    assert pdf_page(model, None, _diagram(1, None)) == 4  # after the plain SYSTEM document's three front pages
    assert pdf_page(model, None, _diagram(1, _UNIT)) == 2
