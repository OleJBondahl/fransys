"""One fact for "a wire strikes a tag": place_labels (first, marker-held, frame-growth) and struck_texts agree on each edge, corner, 1 off (R4410)."""

from __future__ import annotations

import pytest

from fransys_layout.core import Box
from fransys_layout.core.annex import Cand, _frees, _marker_held, free_spot
from fransys_layout.core.clearance import Keep, KeepKind
from fransys_layout.core.outputs import Wire
from fransys_layout.drawing import DrawnText, DrawnWire, struck_texts

from .label_fixtures import bl_first_options, on_page

TAG = Box(60, 104, 16, 8)
EDGES = {
    "top-edge": ((48, 104), (96, 104)),
    "bottom-edge": ((48, 112), (96, 112)),
    "left-edge": ((60, 92), (60, 122)),
    "right-edge": ((76, 92), (76, 122)),
}
WIRES = {
    **EDGES,
    "through": ((48, 108), (96, 108)),
    "corner-point": ((48, 104), (60, 104)),
    "1-above": ((48, 103), (96, 103)),
    "1-below": ((48, 113), (96, 113)),
    "1-left": ((59, 92), (59, 122)),
    "1-right": ((77, 92), (77, 122)),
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


@pytest.mark.parametrize(("kind", "free"), [(KeepKind.MARKER, False), (KeepKind.TEXT, True)])
def test_a_label_may_not_touch_a_marker_box_and_may_touch_a_text(kind: KeepKind, *, free: bool) -> None:
    above = Keep("", Box(TAG.x, TAG.y - 16, TAG.w, 16), kind, "M1")  # its bottom edge is the tag's top edge (R7161)
    assert free_spot(TAG, ([above], []), None) is free
