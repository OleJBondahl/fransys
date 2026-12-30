"""Field case: a board's pin box, two connector functions, crosses a column line in its own unit's set (R7284).

The panel wiring one of its pins names that box by position: the text must name the cell of the box's first pin, and the PDF must write."""

from typing import NamedTuple

import fransys as fr
import pytest
from _drawn_pages import drawn_pages
from _model_build_cover import unit_document
from fransys.colours import BK

from fransys_model.derive import port_designation
from fransys_model.derive.page_reference_text import pdf_page
from fransys_model.layout import Membership, Page, Shown, layout_of


class _Board(NamedTuple):
    board: fr.Device


class _Panel(NamedTuple):
    strip: fr.TerminalStrip


@fr.unit("board", revision=1, interface_version=1, date="2026-12-28", text="Board", by="XX")
def _board(u: fr.Design) -> _Board:
    board = u.device("A1", "DEMO-BOARD-4J", interface=True)
    strip = u.terminal_strip("X9", "DEMO-TB-2.5", 2)
    for n, pin in enumerate((*board.j1.terminals, *board.j2.terminals)[:2], 1):
        fr.series(strip[n].outer, pin, wire=(BK, 0.5))
    return _Board(board)


@fr.unit("panel", revision=1, interface_version=1, date="2026-12-28", text="Panel", by="XX")
def _panel(u: fr.Design) -> _Panel:
    board = u.add(_board, "A2").board
    strip = u.terminal_strip("X1", "DEMO-TB-2.5", 2)
    fr.series(strip[1].outer, board.j1.terminals[0], wire=(BK, 0.5))
    return _Panel(strip)


@pytest.fixture(scope="module")
def built() -> fr.BuildResult:
    d = fr.design("demo_parts")
    d.add(_panel, "U2")
    return fr.build(d, unit_document("panel"))


def test_the_printed_place_of_a_box_is_the_cell_of_its_first_pin_and_the_pdf_writes(built: fr.BuildResult, tmp_path) -> None:
    model = built.model
    pages = layout_of(model, Page)
    boxes: dict[int, list[Membership]] = {}
    for row in layout_of(model, Membership).values():
        if row.shown is Shown.DRAWN and row.port is not None and row.page is not None and "-A1-J" in port_designation(model, row.port):
            boxes.setdefault(pdf_page(model, None, pages[row.page]), []).append(row)
    firsts = {min(rows, key=lambda r: r.rank).cell for rows in boxes.values()}
    assert len({r.cell for rows in boxes.values() for r in rows}) > len(firsts)  # a box stands over a column line
    named = {t.text for page in drawn_pages(model).values() for t in page.texts if t.kind == "WHERE"}
    for number, rows in boxes.items():
        first = min(rows, key=lambda r: r.rank).cell
        assert f"p{number}:{first.column}{first.row}" in named  # the far box's, then the reference back
    fr.write(built, tmp_path / "out")
