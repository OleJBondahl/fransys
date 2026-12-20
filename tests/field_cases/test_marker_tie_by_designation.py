"""KI-970 (designer R5518 item 3): a marker number may not depend on an id; the reading tie ends in the port's printed designation."""

from itertools import combinations
from typing import TYPE_CHECKING

from test_rail_and_plain_boundary_terminals_draw_terminal_symbols_on_the_container import _build
lazy import pytest

import fransys_model.derive.marker_text as mt
from fransys_model.derive.designation import port_designation
from fransys_model.layout import LinkMarker, Page, layout_of

if TYPE_CHECKING:
    from pathlib import Path


def test_two_ends_in_one_cell_read_in_the_order_of_their_designations(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _model = _build(tmp_path).model
    markers = list(layout_of(_model, LinkMarker).values())
    # a pair whose port ids and designations rank differently: the old tie (by id) ordered it the wrong way
    crossed = [
        (a, b)
        for a, b in combinations(markers, 2)
        if a.page == b.page and (a.port.value < b.port.value) != (port_designation(_model, a.port) < port_designation(_model, b.port))
    ]
    assert crossed, "the build holds no pair whose id order differs from its designation order"
    monkeypatch.setattr(mt, "marker_cell", lambda _model, _marker: (1, "A"))
    pages = layout_of(_model, Page)
    for a, b in crossed:
        first, second = sorted((a, b), key=lambda one: port_designation(_model, one.port))
        assert mt._reading_key(_model, pages, first) < mt._reading_key(_model, pages, second)
