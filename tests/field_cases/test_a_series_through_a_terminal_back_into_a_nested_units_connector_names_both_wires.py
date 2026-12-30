"""Field case: a nested unit's connector pin 1 and pin 2 are wired in series through one terminal of the unit around it.
The bug (R6791.5): the terminal's set kept one of its two wires, so the other had no reference and the drawing set was refused."""

from typing import NamedTuple

import fransys as fr
from _model_build_cover import unit_document

from fransys_model.derive import page_document
from fransys_model.derive.stub_text import off_stub_text
from fransys_model.layout import LinkMarker, Page, StarKind, layout_of


class _Board(NamedTuple):
    J7: fr.Device


class _Io(NamedTuple):
    X3: fr.Device


@fr.unit("demo-series-board", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")
def _board(u: fr.Design) -> _Board:
    return _Board(u.device("J7", "DEMO-CONN-2P", interface=True))


@fr.unit("demo-series-unit", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")
def _unit(u: fr.Design) -> _Io:
    connector = u.add(_board, "B1").J7
    strip = u.terminal_strip("X2", "DEMO-TB-2.5", 1)
    fr.series(connector.x1[1], strip[1], connector.x1[2], wire=0.75)
    return _Io(u.device("X3", "DEMO-LAMP-24", unused=True, interface=True))


def test_each_of_the_two_wires_is_drawn_on_the_unit_page_and_referenced_on_the_board_page() -> None:
    design = fr.design("demo_parts", location="C1")
    design.location("C1", "Cabinet")
    design.add(_unit, "U1")
    result = fr.build(design, unit_document("demo-series-unit"), unit_document("demo-series-board"))
    assert [(f.code, f.message) for f in result.findings if f.severity is fr.Severity.ERROR] == []
    markers = layout_of(result.model, LinkMarker).values()
    lines = sorted(
        line[2:]
        for m in markers
        if m.star is StarKind.OFF
        for line, _ in off_stub_text(result.model, page_document(result.model, layout_of(result.model, Page)[m.page]), m)
    )
    assert lines == ["+C1-U1-X2:1", "+C1-U1-X2:1"]  # the board's own pages; the unit's page wires both pin cells (R6599)
    assert not [f for f in result.findings if f.code.startswith("CONNECTION_")]
