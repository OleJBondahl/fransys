"""The title block's text rules: width, cut, one-line fields, the wrapped notice (CC1)."""

from typing import Any

import pytest
from fransys_render.title_text import (
    cut_to_width,
    field_printed,
    fits,
    index_titles,
    notice_line_count,
    notice_pitch_mm,
    notice_room_chars,
    notice_unfit,
    one_line_field,
    text_width_mm,
    title_block_strings,
    wrapped_lines,
)

from electrical_symbols import LIBRARY
from fransys_model.derive import Sizes, TitleBlockFields
from fransys_model.derive.rows_sheet_pages import TitleBlockText

_CELLS = [
    "title",
    "number",
    "revision",
    "revision_date",
    "customer",
    "author",
    "page_title",
    "scope",
    "page",
]
_TEXT = TitleBlockText(labels=frozendict({cell: cell.title() for cell in _CELLS}), ellipsis="…")

_TEN_PT_MM = 10 * 25.4 / 72  # the size the width numbers in these tests were worked out at


def test_cut_to_width_bold_needs_more_cutting_than_regular():
    """`bold` reaches every width computation inside `cut_to_width` (`fits`, the ellipsis's own
    width, and the per-character loop): at a width between the two tables' whole-text widths,
    the regular text fits untouched while the bold text must be cut.
    """
    text = "A somewhat long value"
    size_mm = _TEN_PT_MM
    regular_width = text_width_mm(text, size_mm=size_mm, bold=False, font=LIBRARY.font)
    bold_width = text_width_mm(text, size_mm=size_mm, bold=True, font=LIBRARY.font)
    width_mm = (regular_width + bold_width) / 2
    assert fits(text, size_mm=size_mm, bold=False, width_mm=width_mm, font=LIBRARY.font)
    assert not fits(text, size_mm=size_mm, bold=True, width_mm=width_mm, font=LIBRARY.font)
    assert cut_to_width(text, ellipsis="…", size_mm=size_mm, bold=False, width_mm=width_mm, font=LIBRARY.font) == (
        text,
        False,
    )
    bold_cut, bold_was_cut = cut_to_width(text, ellipsis="…", size_mm=size_mm, bold=True, width_mm=width_mm, font=LIBRARY.font)
    assert bold_was_cut is True
    assert bold_cut != text
    assert bold_cut.endswith("…")


def test_cut_to_width_default_bold_is_false():
    """`cut_to_width`'s own default (`bold=False`) is exercised by omitting the keyword: at a
    width where only the bold rendering needs cutting, the default call must not cut.
    """
    text = "A somewhat long value"
    size_mm = _TEN_PT_MM
    regular_width = text_width_mm(text, size_mm=size_mm, bold=False, font=LIBRARY.font)
    bold_width = text_width_mm(text, size_mm=size_mm, bold=True, font=LIBRARY.font)
    width_mm = (regular_width + bold_width) / 2
    assert cut_to_width(text, ellipsis="…", size_mm=size_mm, width_mm=width_mm, font=LIBRARY.font) == (text, False)


def test_cut_to_width_loop_uses_bold_metrics_not_regular():
    """The per-character loop's own `text_width_mm(candidate, ..., bold=bold)` call must use
    the bold table too, not just the initial `fits` check: at a width between the bold and
    regular cumulative widths of a bold-heavy repeated character, cutting bold text stops
    three characters earlier than cutting the same text with the loop's bold flag dropped.
    """
    size_mm = _TEN_PT_MM
    text = "m" * 20  # bold 'm' is noticeably wider than regular 'm' in the bundled font
    ellipsis_width = text_width_mm("…", size_mm=size_mm, bold=True, font=LIBRARY.font)
    bold_9 = text_width_mm("m" * 9, size_mm=size_mm, bold=True, font=LIBRARY.font)
    regular_10 = text_width_mm("m" * 10, size_mm=size_mm, bold=False, font=LIBRARY.font)
    bold_10 = text_width_mm("m" * 10, size_mm=size_mm, bold=True, font=LIBRARY.font)
    budget = (bold_9 + bold_10) / 2  # between 9 and 10 bold ms
    assert regular_10 <= budget  # the regular table would keep a tenth m: the test can tell
    width_mm = budget + ellipsis_width
    assert not fits(text, size_mm=size_mm, bold=True, width_mm=width_mm, font=LIBRARY.font)
    kept, was_cut = cut_to_width(text, ellipsis="…", size_mm=size_mm, bold=True, width_mm=width_mm, font=LIBRARY.font)
    assert was_cut is True
    assert kept == "m" * 9 + "…"


def test_cut_to_width_stops_strictly_before_the_width_not_at_it():
    """The loop's own `> budget` (not `>=`) keeps a character whose running width lands
    exactly on the budget: at that exact boundary, "AB" is kept whole and only the following
    character is cut, proving the comparison is strict.
    """
    text = "ABCDEFGH"

    def _exact(size_mm: float) -> bool:  # float sums must give back the budget exactly
        e, c = text_width_mm("…", size_mm=size_mm, font=LIBRARY.font), text_width_mm("AB", size_mm=size_mm, font=LIBRARY.font)
        return (e + c) - e == c

    size_mm = next(s for s in (10.0, 9.0, 8.0, 12.0, 11.0, 7.0) if _exact(s))
    ellipsis_width = text_width_mm("…", size_mm=size_mm, bold=False, font=LIBRARY.font)
    candidate_width = text_width_mm("AB", size_mm=size_mm, bold=False, font=LIBRARY.font)
    width_mm = ellipsis_width + candidate_width
    assert not fits(text, size_mm=size_mm, width_mm=width_mm, font=LIBRARY.font)
    assert cut_to_width(text, ellipsis="…", size_mm=size_mm, width_mm=width_mm, font=LIBRARY.font) == ("AB…", True)


def test_notice_lines_of_empty_text_is_no_lines():
    """The `not words` guard: no words at all returns no lines."""
    assert wrapped_lines("", width_mm=100, font_mm=10, font=LIBRARY.font) == ()


def test_notice_lines_of_one_word_returns_it_unwrapped():
    """A single word never enters the `for` loop body at all -- the post-loop
    `lines.append(current)` is what actually returns it.
    """
    assert wrapped_lines("OneWord", width_mm=100, font_mm=10, font=LIBRARY.font) == ("OneWord",)


def test_notice_lines_splits_two_words_that_do_not_fit_together():
    """The loop's `else` branch: when the combined candidate is too wide, the first word
    ends its own line and the second starts a new one -- neither dropped nor merged.
    """
    size_mm = 10
    word1, word2 = "wordone", "wordtwo"
    combined_width = text_width_mm(f"{word1} {word2}", size_mm=size_mm, font=LIBRARY.font)
    single_widths = (text_width_mm(word1, size_mm=size_mm, font=LIBRARY.font), text_width_mm(word2, size_mm=size_mm, font=LIBRARY.font))
    width_mm = (max(single_widths) + combined_width) / 2
    assert width_mm > max(single_widths)  # each word alone fits
    assert width_mm < combined_width  # together they do not
    assert wrapped_lines(f"{word1} {word2}", width_mm=width_mm, font_mm=size_mm, font=LIBRARY.font) == (word1, word2)


def test_notice_lines_keeps_two_words_together_at_the_exact_boundary():
    """The loop's own `<= width_mm` (not `<`) keeps two words on one line when their combined
    width lands exactly on `width_mm`, proving the comparison is inclusive, not strict.
    """
    size_mm = 10
    text = "wordone wordtwo"
    width_mm = text_width_mm(text, size_mm=size_mm, font=LIBRARY.font)
    assert wrapped_lines(text, width_mm=width_mm, font_mm=size_mm, font=LIBRARY.font) == (text,)


# -- the capped notice, the strings of a title block, the frame labels ------------------------

_SIZES = Sizes(label=2.5, body=3.4, heading_2=4.8, heading_1=6.9, title_band_mm=20)
_ROOMS = {
    "title": 80.0,
    "number": 40.0,
    "revision": 20.0,
    "revision_date": 20.0,
    "customer": 40.0,
    "author": 40.0,
    "page_title": 60.0,
    "scope": 30.0,
}


def _fields(**over: Any) -> TitleBlockFields:
    base: dict[str, Any] = {
        "title": "T",
        "number": "N",
        "customer": "C",
        "revision": "A",
        "revision_date": "2026",
        "author": "me",
        "page_title": "Page",
        "scope": "S",
    }
    return TitleBlockFields(**(base | over))


def test_field_printed_returns_base_fits_and_printed():
    """A text that fits prints whole; one that misses prints cut, the base kept for the finding."""
    room = text_width_mm("short", size_mm=3.4, font=LIBRARY.font) + 0.01
    assert field_printed("short", ellipsis="…", room_mm=room, size_mm=3.4, font=LIBRARY.font) == (
        "short",
        True,
        "short",
    )
    base, ok, shown = field_printed("short and longer", ellipsis="…", room_mm=room, size_mm=3.4, font=LIBRARY.font)
    assert (base, ok) == ("short and longer", False)
    assert shown.endswith("…")
    assert fits(shown, size_mm=3.4, width_mm=room, font=LIBRARY.font)


def test_one_line_field_takes_the_first_shorter_form_that_fits():
    """The shorter form prints when only it fits; with none fitting the last one is the base."""
    room = text_width_mm("mid", size_mm=3.4, font=LIBRARY.font) + 0.01
    assert one_line_field("a much longer text", size_mm=3.4, width_mm=room, shorter=("mid", "m"), font=LIBRARY.font) == (
        "mid",
        True,
    )
    assert one_line_field("long one", size_mm=3.4, width_mm=0.1, shorter=("long", "lo"), font=LIBRARY.font) == (
        "lo",
        False,
    )


def test_notice_lines_wrap_a_known_sentence_at_a_known_width():
    """Three words, room for two on a line: the third starts the second line."""
    width = text_width_mm("alpha beta", size_mm=2.5, font=LIBRARY.font) + 0.01
    assert wrapped_lines("alpha beta gamma", width_mm=width, font_mm=2.5, font=LIBRARY.font) == ("alpha beta", "gamma")


def test_notice_unfit_counts_the_lines_against_the_capacity():
    """Two lines fit a capacity of two and miss a capacity of one; no text never misses."""
    width = text_width_mm("alpha beta", size_mm=2.5, font=LIBRARY.font) + 0.01
    text = "alpha beta gamma"
    assert notice_unfit(text, width_mm=width, font_mm=2.5, capacity=1, font=LIBRARY.font) is True
    assert notice_unfit(text, width_mm=width, font_mm=2.5, capacity=2, font=LIBRARY.font) is False
    assert notice_unfit("", width_mm=width, font_mm=2.5, capacity=0, font=LIBRARY.font) is False


def test_notice_room_chars_is_the_sample_estimate_to_the_ten_below():
    """Ten sample sentences wide and two lines: 43 characters a width, 86 chars, 80 below."""
    sample = "the quick brown fox jumps over the lazy dog"
    width = text_width_mm(sample, size_mm=2.5, font=LIBRARY.font)
    assert notice_room_chars(width, font_mm=2.5, capacity=2, font=LIBRARY.font) == 80
    assert notice_room_chars(width, font_mm=2.5, capacity=0, font=LIBRARY.font) == 0


def test_title_block_strings_print_the_base_when_it_fits():
    """Every field fits: printed is the text per slot."""
    got = title_block_strings(_fields(), _ROOMS, _SIZES, _TEXT, notice=(30, 2), font=LIBRARY.font)
    assert got.printed["title"] == "T"
    assert set(got.printed) == set(_ROOMS)
    assert got.notice == ()


def test_title_block_strings_print_the_shorter_form_when_only_it_fits():
    """A page title too long for its room prints its shorter form."""
    rooms = _ROOMS | {"page_title": text_width_mm("Short", size_mm=3.4, font=LIBRARY.font) + 0.01}
    fields = _fields(page_title="A very long page title indeed", page_title_shorter=("Short",))
    got = title_block_strings(fields, rooms, _SIZES, _TEXT, notice=(30, 2), font=LIBRARY.font)
    assert got.printed["page_title"] == "Short"


@pytest.mark.rule("PAGE")
@pytest.mark.parametrize(
    ("scope", "room"), [pytest.param("Scope that is far too long", 6.0, marks=pytest.mark.rule("TITLE-TEXT-CUT"), id="TITLE-TEXT-CUT")]
)
def test_title_block_strings_cut_with_an_ellipsis(scope, room):
    """No form fits: the printed text is cut with `…`."""
    fields = _fields(scope=scope, page_title_shorter=("x",))
    rooms = _ROOMS | {"scope": room}
    got = title_block_strings(fields, rooms, _SIZES, _TEXT, notice=(30, 2), font=LIBRARY.font)
    assert got.printed["scope"].endswith("…")


def test_title_block_strings_cap_the_notice_to_the_capacity():
    """A notice of three lines in a two-line cell shows two lines."""
    width = text_width_mm("alpha beta", size_mm=2.5, font=LIBRARY.font) + 0.01
    fields = _fields(notice="alpha beta gamma delta epsilon zeta")
    got = title_block_strings(fields, _ROOMS, _SIZES, _TEXT, notice=(width, 2), font=LIBRARY.font)
    assert len(got.notice) == 2
    assert got.notice == wrapped_lines(fields.notice, width_mm=width, font_mm=2.5, font=LIBRARY.font)[:2]


@pytest.mark.parametrize(("height", "font", "count"), [(18, 1.8, 8), (30, 1.8, 13), (18, 2.5, 6), (2.15, 1.8, 0)])
def test_the_notice_holds_whole_lines_of_one_and_a_fifth_em(height, font, count):
    assert notice_pitch_mm(font) == pytest.approx(font * 1.2)
    assert notice_line_count(height, font_mm=font) == count


def test_index_titles_print_whole_without_a_title_cell_and_cut_or_shorten_with_one():
    from fransys_model.derive import PageIndexRow

    long, short = "A very long page title indeed", "Short"
    row = PageIndexRow(title=long, shorter=(short,), destination="d", page=2)
    bare = PageIndexRow(title=long, shorter=(), destination="d", page=2)
    assert index_titles((row, bare), "…", _SIZES, None, font=LIBRARY.font) == (long, long)
    room = text_width_mm(short, size_mm=_SIZES.body, font=LIBRARY.font) + 0.1
    shown = index_titles((row, bare), "…", _SIZES, room, font=LIBRARY.font)
    assert shown[0] == short
    assert shown[1].endswith("…")
    assert text_width_mm(shown[1], size_mm=_SIZES.body, font=LIBRARY.font) <= room
