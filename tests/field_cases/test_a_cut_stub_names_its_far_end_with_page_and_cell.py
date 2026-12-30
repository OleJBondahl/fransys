"""Field case: a lamp wired to pin 1 of a board unit's connector, the board drawn on its own pages.
The bug (KI-1075): a cut stub names its far pin but not the page and cell it is drawn at, so the reader cannot find it.
Fixed (R6257, R6466, R7141): `off_stub_text` prints `p<page>:<cell>` under the name; into another PDF, the name alone."""

import re
from dataclasses import replace
from typing import TYPE_CHECKING, cast

from _expected_codes import expect_codes
from fransys_el.placement_views import marker_boxes
from fransys_el.placement_widest import widest_place
from test_black_box_prints_no_instance_tag import _container_texts
from test_marker_prints_no_place_its_page_states import _build

from electrical_symbols import LIBRARY, MARKER_FACING
from fransys_model.derive import page_document, position_at
from fransys_model.derive.stub_text import off_stub_text
from fransys_model.kernel import Origin, evolve, make_id
from fransys_model.layout import FrameCell, LinkMarker, Membership, Page, Shown, StarKind, layout_of

if TYPE_CHECKING:
    from pathlib import Path

    from fransys_layout.core import Orientation

_PLACED = re.compile(r"(^| )p\d+:\S+$")


def _place(lines: tuple[tuple[str, object], ...]) -> str:
    """The place under the stub's first name."""
    return lines[1][0]


def test_every_cut_stub_line_ends_with_the_page_and_cell_of_its_far_end(tmp_path: Path) -> None:
    result = _build(tmp_path, documented=False)
    expect_codes(result, "UNPRINTED_SET")
    model = result.model
    texts = [tuple(line for line, _ in off_stub_text(model, None, m)) for m in layout_of(model, LinkMarker).values() if m.star is StarKind.OFF]
    placed = [lines for lines in texts if len(lines) > 1]
    assert [bool(_PLACED.search(place)) for lines in placed for place in lines[1::2]] == [True]
    assert [name for lines in texts for name in lines[::2] if _PLACED.search(name)] == []


def test_a_stub_into_another_pdf_names_its_far_end_alone_in_a_box_of_the_widest_form(tmp_path: Path) -> None:
    for model in (_container_texts()[0], _build(tmp_path).model):
        stubs = [m for m in layout_of(model, LinkMarker).values() if m.star is StarKind.OFF]
        assert stubs
        for stub in stubs:
            lines = [line for line, _ in off_stub_text(model, page_document(model, layout_of(model, Page)[stub.page]), stub)]
            assert stub.facing
            room = "\n".join((*lines, widest_place(model, LIBRARY)))  # ROOM-BY-MODEL
            box = marker_boxes(LIBRARY, room)[cast("Orientation", MARKER_FACING[stub.facing.name])]
            assert (len(lines), stub.width, stub.height) == (1, box.w, box.h)


def test_a_far_end_drawn_twice_is_cited_at_its_first_placement(tmp_path: Path) -> None:
    """R6257 Q2: a far function drawn at two places is cited by the first in `placement_key` order, wherever the rows were added."""
    result = _build(tmp_path, documented=False)
    expect_codes(result, "UNPRINTED_SET")
    model = result.model
    stub = next(m for m in layout_of(model, LinkMarker).values() if m.star is StarKind.OFF and len(off_stub_text(model, None, m)) > 1)
    far = stub.pairs[0].far
    row = next(r for r in layout_of(model, Membership).values() if r.port == far and r.shown is Shown.DRAWN)
    assert row.page is not None
    pages = layout_of(model, Page)
    alone = position_at(model, None, pages[stub.page], pages[row.page], FrameCell(column=row.cell.column, row=row.cell.row))
    first, last = (
        replace(row, id=make_id(Membership, (*row.key, t)), key=(*row.key, t), cell=c)
        for t, c in (("a", FrameCell(column=1, row="A")), ("z", FrameCell(column=99, row="Z")))
    )
    twice = evolve(model, put=[last, first], origin=Origin(file="<test>", line=1, note="the far function drawn again"))
    assert _place(off_stub_text(model, None, stub)) == alone
    moved = position_at(model, None, pages[stub.page], pages[row.page], FrameCell(column=1, row="A"))
    assert moved != alone
    assert _place(off_stub_text(twice, None, stub)) == moved
    assert off_stub_text(evolve(model, put=[last], origin=Origin(file="<test>", line=1, note="drawn again later")), None, stub)[1][0].endswith(alone)
