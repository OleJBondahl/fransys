"""The three title-block findings of `fransys_render.sheet_check`, built on the pdf test models.

They moved to render with the title block (render-0019); the models come from this package's
`_build` helpers, which the render tests do not have.
"""

import dataclasses
from decimal import Decimal

import pytest
from _build import _ORIGIN, document, drawing_set, layout_page, location, model
from _model_build_cover import CABINET_PAGES, SYSTEM_PAGES
from fransys_render import sheet_check, sheets
from library_records import drawing_library

from electrical_symbols import LIBRARY
from fransys_model.derive import DiagramSheet, document_sheets_of, title_block_forms
from fransys_model.kernel import Severity, evolve, make_id
from fransys_model.layout import SheetFormat, Words, layout_of

_PRESET = CABINET_PAGES


def _cabinet(fmt: SheetFormat | None = None):
    c1 = location("C1", "Demo cabinet")
    ds = drawing_set("ds1", location=c1)
    page = layout_page("p1", drawing_set=ds, number=1, sheet_format=fmt)
    doc = document(
        "d1",
        pages=_PRESET,
        subject=c1,
        cover="# Cover",
        notes=None,
    )
    return model(*[r for r in (c1, fmt, ds, page, doc) if r is not None]), doc


def _tight(height: int) -> SheetFormat:
    key = ("sheet_format", f"tight{height}")
    return SheetFormat(
        id=make_id(SheetFormat, key),
        key=key,
        name=f"tight{height}",
        width_mm=420,
        height_mm=297,
        content_x_mm=10,
        content_y_mm=10,
        content_width_mm=400,
        content_height_mm=height,
        frame_columns=6,
        frame_rows=4,
        module_mm=Decimal("2.5"),
    )


def _only(findings, code):
    return [f for f in findings if f.code == code]


def test_title_block_no_room_absent_for_the_house_sheets_exact_20mm_band():
    m, _doc = _cabinet()
    assert _only(sheet_check(m, document_sheets_of(m, ()), LIBRARY), "TITLE_BLOCK_NO_ROOM") == []


def test_title_block_no_room_absent_for_a_20mm_band_and_present_for_a_19mm_one():
    """The off-by-one: 20 mm fits, one mm less does not."""
    m20, _doc = _cabinet(_tight(257))  # band = (297-10) - (10+257) = 20
    assert _only(sheet_check(m20, document_sheets_of(m20, ()), LIBRARY), "TITLE_BLOCK_NO_ROOM") == []
    m19, doc = _cabinet(_tight(258))
    (finding,) = _only(sheet_check(m19, document_sheets_of(m19, ()), LIBRARY), "TITLE_BLOCK_NO_ROOM")
    assert finding.subjects == (doc.id,)
    assert "19" in finding.message


def test_title_block_no_room_is_a_warning_naming_the_sheet_format_and_its_band_height():
    m, doc = _cabinet(_tight(265))  # band = (297-10) - (10+265) = 12
    (finding,) = _only(sheet_check(m, document_sheets_of(m, ()), LIBRARY), "TITLE_BLOCK_NO_ROOM")
    assert finding.severity is Severity.WARNING
    assert finding.subjects == (doc.id,)
    assert "tight265" in finding.message
    assert "12" in finding.message


def _notice_model(notice: str):
    c1 = location("C1", "Demo cabinet")
    doc = document(
        "d1",
        pages=_PRESET,
        subject=c1,
        cover="# Cover",
        notice=notice,
    )
    return model(c1, doc), doc


def test_notice_overflow_names_the_document_and_where_the_notice_is_authored():
    """pdf-0036: the finding reads `Document.notice`, needs no `Project`, and its fix text names
    `fr.document(notice=...)`."""
    m, doc = _notice_model("Property of Demo Co. " * 40)
    (finding,) = _only(sheet_check(m, document_sheets_of(m, ()), LIBRARY), "TITLE_BLOCK_NOTICE_OVERFLOW")
    assert finding.subjects == (doc.id,)
    assert "fr.document(notice=" in finding.message


def test_a_notice_that_fits_raises_no_overflow_finding():
    m, _doc = _notice_model("(c) Demo AS")
    assert sheet_check(m, document_sheets_of(m, ()), LIBRARY) == ()


def _narrow(width: int) -> SheetFormat:
    key = ("sheet_format", f"narrow{width}")
    return SheetFormat(
        id=make_id(SheetFormat, key),
        key=key,
        name=f"narrow{width}",
        width_mm=width,
        height_mm=297,
        content_x_mm=10,
        content_y_mm=10,
        content_width_mm=width - 20,
        content_height_mm=257,  # band 20
        frame_columns=2,
        frame_rows=4,
        module_mm=Decimal("2.5"),
    )


def test_title_block_no_room_when_the_title_width_is_under_the_authored_one():
    """The title block never shrinks: 140 mm wide leaves 100 mm of title, 135 mm only 95."""
    wide, _doc = _cabinet(_narrow(140))
    assert _only(sheet_check(wide, document_sheets_of(wide, ()), LIBRARY), "TITLE_BLOCK_NO_ROOM") == []
    assert all(s.counter_box for s in sheets(document_sheets_of(wide, ()), LIBRARY).values())
    narrow, doc = _cabinet(_narrow(135))
    (finding,) = _only(sheet_check(narrow, document_sheets_of(narrow, ()), LIBRARY), "TITLE_BLOCK_NO_ROOM")
    assert finding.subjects == (doc.id,)
    assert "95mm wide, under the required 97.5mm" in finding.message
    drawn = sheets(document_sheets_of(narrow, ()), LIBRARY).values()
    assert drawn
    assert all(s.counter_box is None and s.logo_box is None for s in drawn)


def _texts_at(m, height: str):
    """`m` with a library whose label and body capitals are `height` mm."""
    library = drawing_library()
    heights = frozendict({**library.heights, "smallest": Decimal(height), "body": Decimal(height)})
    return evolve(evolve(m, remove=(library.id,)), put=(dataclasses.replace(library, heights=heights),), origin=_ORIGIN)


def test_title_block_stack_overlap_is_an_error_at_a_large_text_height():
    """A 4 mm label and a 4 mm value need a 28.0669 mm band; the house sheet gives 20."""
    m, doc = _cabinet()
    m = _texts_at(m, "4")
    (finding,) = _only(sheet_check(m, document_sheets_of(m, ()), LIBRARY), "TITLE_BLOCK_STACK_OVERLAP")
    assert finding.severity is Severity.ERROR
    assert finding.subjects == (doc.id,)
    assert "the title-block band is 20 mm and the text height needs at least 28.0669 mm" in (finding.message)
    assert "use a sheet format whose title-block band is at least that height" in finding.message


def test_title_block_stack_overlap_fires_one_mm_under_the_need_and_not_at_it():
    """Text 3.5 mm needs a 25.8866 mm band: `_tight(252)` gives 25, `_tight(251)` gives 26.

    A format's content height is whole mm, so 26 is the least band at or over the need.
    """
    under, doc = _cabinet(_tight(252))
    under = _texts_at(under, "3.5")
    (finding,) = _only(sheet_check(under, document_sheets_of(under, ()), LIBRARY), "TITLE_BLOCK_STACK_OVERLAP")
    assert finding.subjects == (doc.id,)
    assert "band is 25 mm and the text height needs at least 25.8866 mm" in finding.message
    at, _doc = _cabinet(_tight(251))
    at = _texts_at(at, "3.5")
    assert _only(sheet_check(at, document_sheets_of(at, ()), LIBRARY), "TITLE_BLOCK_STACK_OVERLAP") == []


def test_title_block_stack_overlap_absent_at_the_library_heights():
    m, _doc = _cabinet()
    assert _only(sheet_check(m, document_sheets_of(m, ()), LIBRARY), "TITLE_BLOCK_STACK_OVERLAP") == []
    assert sheet_check(m, document_sheets_of(m, ()), LIBRARY) == ()


def test_the_title_block_forms_list_the_document_fields_then_each_pages_and_the_scope_once():
    m, doc = _cabinet()
    listing = document_sheets_of(m, ())[doc.id]
    forms = title_block_forms(m, doc.id, listing)
    names = [f.field for f in forms]
    assert names[:6] == ["title", "number", "customer", "revision", "revision_date", "author"]
    pages = [p for p in listing.pages if p.group]
    assert names.count("page_title") == len(pages) > 0
    assert names.count("scope") == len({p.group for p in pages})
    titled = [f for f in forms if f.field == "page_title"]
    assert [f.forms for f in titled] == [(p.fields.page_title, *p.fields.page_title_shorter) for p in pages]


_LONG = "Overlong " * 30


def _worded(m, key: str):
    """`m` with the `[words]` entry `key` far wider than any title-block cell."""
    record = next(iter(layout_of(m, Words).values()))
    new = dataclasses.replace(record, words=frozendict({**record.words, key: _LONG}))
    return evolve(evolve(m, remove=(record.id,)), put=(new,), origin=_ORIGIN)


@pytest.mark.parametrize(
    ("preset", "key", "where"),
    [
        (SYSTEM_PAGES, "block_diagram", "BLOCK_DIAGRAM"),
        (_PRESET, "schematic", "SCHEMATIC"),
        (_PRESET, "parts_list", "PARTS_LIST"),  # the control: a list page always had a group
    ],
)
def test_a_page_without_a_group_has_its_over_wide_title_found(preset, key, where):
    """Two diagram sheets print one title and give one finding."""
    c1 = location("C1", "Demo cabinet")
    doc = document("d1", pages=preset, subject=None if preset is SYSTEM_PAGES else c1, cover="# Cover")
    m = _worded(model(c1, doc), key)
    listings = document_sheets_of(m, tuple(DiagramSheet(reading=None, number=n) for n in (1, 2)))
    (finding,) = _only(sheet_check(m, listings, LIBRARY), "TITLE_BLOCK_TEXT_OVERFLOW")
    assert finding.message.startswith(f"page_title ({where}): ")


def test_an_over_wide_words_label_is_found_once():
    m, doc = _cabinet()
    m = _worded(m, "customer")
    (finding,) = _only(sheet_check(m, document_sheets_of(m, ()), LIBRARY), "TITLE_BLOCK_TEXT_OVERFLOW")
    assert finding.subjects == (doc.id,)
    assert finding.message.startswith("label.customer ([words]): ")
