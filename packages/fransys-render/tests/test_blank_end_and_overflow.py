"""A blank cable end draws nothing; an end label keeps its side; a title-block overflow finding names its remedy by field."""

import re
from decimal import Decimal

from fransys_render._cable_ink import CableSvg
from fransys_render._cable_pen import Pen
from fransys_render.cables import _end
from fransys_render.sheet_check import _overflow

from electrical_symbols import LIBRARY
from fransys_layout import PlacedEnd
from fransys_model.kernel import make_id
from fransys_model.vocab import Document, Item


def test_a_blank_end_draws_no_box_label_or_cell() -> None:
    item = make_id(Item, ("item", "x"))
    end = PlacedEnd(
        item=item,
        top=True,
        blank=True,
        label="",
        x=0,
        y=0,
        width=40,
        height=16,
        cells=(),
    )
    ink = CableSvg(Pen(LIBRARY, module_mm=Decimal("2.5"), text_height_mm=Decimal("2.5"), pad_g=2, font_g=11, ink="black"))
    _end(ink, end)  # a blank end draws nothing
    assert ink.body() == ""


def _label_y(*, top: bool) -> float:
    end = PlacedEnd(item=make_id(Item, ("item", "x")), top=top, blank=False, label="LBL", x=0, y=40, width=40, height=16, cells=())
    ink = CableSvg(Pen(LIBRARY, module_mm=Decimal("2.5"), text_height_mm=Decimal("2.5"), pad_g=2, font_g=11, ink="black"))
    _end(ink, end)
    (label,) = re.findall(r'<text [^>]*\by="([0-9.\-]+)"[^>]*>LBL</text>', ink.body())
    return float(label)


def test_an_end_label_hangs_above_a_top_box_and_below_a_bottom_one() -> None:
    box_top, box_bottom = 40 * 2.5 / 8, 56 * 2.5 / 8  # the end box y and y + height, in mm
    assert _label_y(top=True) < box_top
    assert _label_y(top=False) > box_bottom


def test_only_a_page_title_overflow_points_at_the_block_text() -> None:
    subject = make_id(Document, ("document", "d"))
    page_title = _overflow(subject, "page_title", "p2", "A very long page title")
    assert page_title.code == "TITLE_BLOCK_TEXT_OVERFLOW"
    assert page_title.subjects == (subject,)
    assert "d.group text or the fr.unit(title=)" in page_title.message
    assert "d.location text" in _overflow(subject, "scope", "p2", "+C1 Long").message
    assert _overflow(subject, "label.scope", "[words]", "Long").message.endswith("; shorten that label's [words] entry")
    assert "'A very long page title'" in page_title.message
    title = _overflow(subject, "title", "p2", "Long")
    assert title.message.endswith("cut with '…'")
