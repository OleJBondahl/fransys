"""`table_source`: the two-row split rule, the whole block, the repeated heading (pdf-0027)."""

import pypdfium2
import pytest
import typst
from fransys_pdf._pages import _revision_table
from fransys_pdf._tables import Split, merged_rows, table_source

from fransys_model.derive.rows_document_row import RevisionRow

_ROW = ["text(1)", "text(2)"]


def _source(rows: int, **kw: Split) -> str:
    return table_source(["auto", "1fr"], ["text(a)", "text(b)"], [_ROW] * rows, rule="0.18mm", **kw)


def test_a_table_of_three_rows_is_one_unbreakable_block():
    text = _source(3)
    assert text.startswith("#block(breakable: false)[")
    assert "rowspan" not in text


def test_a_table_of_four_rows_pins_its_first_two_and_last_two_rows():
    text = _source(4)
    assert not text.startswith("#block(breakable: false)")
    assert text.count("rowspan: 2") == 2


def test_five_rows_give_two_span_cells_and_one_free_row():
    assert _source(5).count("rowspan: 2") == 2


def test_a_titled_table_repeats_its_heading_with_cont_and_names_its_anchor():
    text = _source(6, split=("-X1 (cont.)", "term0", None))
    assert "-X1 (cont.)" in text
    assert "locate(<term0>)" in text
    assert text.rstrip("\n ]").endswith("<term0>")


def test_an_untitled_table_has_no_repeat():
    assert "(cont.)" not in _source(6)


@pytest.mark.rule("LISTS")
def test_a_channel_straddling_the_old_split_stays_in_one_span():
    channels = ["a", "a", "b", "b", "b", "c", "c", "d", "d"]  # b's three pins were free to break after the second
    text = table_source(["auto", "1fr"], ["text(a)", "text(b)"], [_ROW] * 9, rule="0.18mm", split=("", "", channels))
    assert "rowspan: 3" in text
    plain = table_source(["auto", "1fr"], ["text(a)", "text(b)"], [_ROW] * 9, rule="0.18mm")
    assert "rowspan: 3" not in plain


def _list_table(rows: int) -> str:
    body = [[f'text("row{i:02d}")', 'text("x")'] for i in range(rows)]
    return table_source(["auto", "1fr"], ['text("HEAD")', 'text("b")'], body, rule="0.18mm", split=("TITLE (cont.)", "term0", None))


def _revisions(rows: int) -> str:
    entries = tuple(
        RevisionRow(version=1, revision=1, label=f"row{i:02d}", date="d", text="t", created="a", checked="b", approved="c") for i in range(rows)
    )
    return _revision_table(entries, ("HEAD", "b", "c", "d", "e", "f"), 30.0, "0.18mm")


@pytest.mark.rule("LISTS")
@pytest.mark.parametrize("rows", [3, 4, 5, 12, 30])
@pytest.mark.parametrize(("build", "titled"), [(_list_table, True), (_revisions, False)])
def test_a_table_split_over_pages_keeps_two_rows_each_side_and_repeats_its_header(rows: int, build, *, titled: bool) -> None:
    """Every start height of a 50 mm column: the split falls between rows, or the table moves whole."""
    split_at = 0
    for filler in range(0, 46, 3):
        source = f"#set page(width: 120mm, height: 60mm, margin: 5mm)\n#set text(size: 9pt)\n#block(height: {filler}mm)[FILL]\n{build(rows)}\n"
        pages = [page.get_textpage().get_text_range() for page in pypdfium2.PdfDocument(typst.compile(source.encode(), format="pdf"))]
        held = [(text, text.count("row")) for text in pages if "row" in text]
        assert sum(count for _, count in held) == rows
        assert all("HEAD" in text for text, _ in held)
        assert ["(cont.)" in text for text, _ in held] == [titled and i > 0 for i in range(len(held))]
        if len(held) > 1:
            split_at += 1
            if titled:  # the revision table repeats its header only; the two-row minimum is the list table's
                assert rows >= 4
                assert min(count for _, count in held) >= 2
    assert split_at or rows < 4, "no start height split the table: the sweep proves nothing"


def test_a_cell_merges_only_inside_its_parent_column_and_group():
    """Equal pins of two devices stay two cells. Can-fail: no `inside` merges them into one `rowspan`."""
    rows = [["a", "1"], ["b", "1"], ["b", "1"], ["b", "1"]]
    out = merged_rows(rows, ["end_a", "pin_a"], [0, 0, 0, 1], {"pin_a": "end_a"})
    assert [len(cells) for cells in out] == [2, 2, 0, 2]
