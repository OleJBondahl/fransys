"""One fact for "a wire strikes a tag": place_labels (first, marker-held, frame-growth) and struck_texts agree on each edge, corner, 1 off (R4410)."""

from __future__ import annotations

import pytest

from fransys_layout.core import Box
from fransys_layout.core.annex import Cand, _frees, _marker_held
from fransys_layout.core.clearance import Keep, KeepKind
from fransys_layout.core.outputs import Wire
from fransys_layout.drawing import DrawnText, DrawnWire, struck_texts

from .label_fixtures import bl_first_options, on_page

TAG = Box(80, 112, 16, 8)
EDGES = {
    "top-edge": ((64, 112), (112, 112)),
    "bottom-edge": ((64, 120), (112, 120)),
    "left-edge": ((80, 100), (80, 130)),
    "right-edge": ((96, 100), (96, 130)),
}
WIRES = {
    **EDGES,
    "through": ((64, 116), (112, 116)),
    "corner-point": ((64, 112), (80, 112)),
    "1-above": ((64, 111), (112, 111)),
    "1-below": ((64, 121), (112, 121)),
    "1-left": ((79, 100), (79, 130)),
    "1-right": ((97, 100), (97, 130)),
}
STRUCK = {"through"}  # an edge run is clear (layout-0472)


@pytest.mark.parametrize("name", list(WIRES))
def test_place_labels_keeps_a_tag_off_every_wire_that_meets_its_box(name: str) -> None:
    case = on_page((("S1", 88, 96),), wires=(Wire("n1", 1, WIRES[name], "straight"),))
    (label,), _ = case.run(bl_first_options())
    assert (label.box != TAG) is (name in STRUCK)


@pytest.mark.parametrize("name", list(WIRES))
def test_struck_texts_counts_the_same_wires(name: str) -> None:
    text = DrawnText("t", TAG, "k", "NW")
    assert bool(struck_texts([DrawnWire("n1", WIRES[name], "s")], [text])) is (name in STRUCK)


@pytest.mark.parametrize("name", list(EDGES))
def test_a_wire_on_each_edge_leaves_the_marker_held_and_the_frame_growth_paths_clear(name: str) -> None:
    (x1, y1), (x2, y2) = EDGES[name]
    wire = Keep("", Box(x1, y1, x2 - x1, y2 - y1), KeepKind.WIRE, "")
    assert _marker_held([Cand("NW", TAG, turned=False)], ([Keep("", TAG, KeepKind.MARKER, "M1")], [wire]), None) is not None
    assert _frees(TAG, ((), [wire]), "S1", None)
