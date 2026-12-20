"""Field case: a box at the left edge of a schematic page's content keeps a gap to the frame line.
The bug: the schematic placed its ink on the content edge, so the box and its tag sat on the frame line and read as touching it.
Fixed by layout-0187, schematic content keeps the diagram's one `page_pad` inside the frame line (spec EXACT-SIZES E11)."""

from typing import Any

import fransys as fr
from _drawn_pages import drawn_pages
from _factory import folded
from _model_build_cover import unit_document

from electrical_symbols import LIBRARY
from fransys_layout.geometry import WIRING_GRID
from fransys_layout.symbols import library_symbol, symbol_shape
from fransys_model.layout import tuning_of


@folded
def _built() -> fr.BuildResult:
    """One relay on two terminals in a cabinet."""
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    with d.group("G", "Group"):
        k = d.device("K1", "DEMO-RLY-2CO-24")
        x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 2)
        fr.series(x1[1].inner, k.coil["A1"], wire=("WH", 0.75))
        fr.series(x1[2].inner, k.coil["A2"], wire=("WH", 0.75))
    return fr.build(d, unit_document(cab))


def _left_edges() -> tuple[Any, ...]:
    """The left edge of the keep-out (body and text slots) of every drawn symbol, for one relay."""
    edges = []
    for drawing in drawn_pages(_built().model).values():
        for one in drawing.symbols:
            shape = symbol_shape(library_symbol(LIBRARY, one.key), LIBRARY)
            edges.append(one.x + min(box.x for box in (shape.body, *shape.slots.values())))
    return tuple(edges)


def test_a_box_at_the_left_edge_clears_the_frame_line_by_the_page_pad() -> None:
    """The leftmost drawn box's left edge is at least the house `page_pad` from x = 0."""
    page_pad = tuning_of(_built().model).page_pad * WIRING_GRID
    edge = min(_left_edges())
    assert edge >= page_pad, (edge, page_pad)
