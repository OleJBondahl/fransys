"""Field case (invented circuit): connectors daisy-chained from a low pin to a higher one hung one step lower each, a staircase.
Trunks that do not overlap now share a level, so the boxes under them stand level (R6683, HUNG-ROW-LEVEL)."""

from itertools import pairwise

import fransys as fr
from _model_build_cover import cabinet_document
from fransys.colours import BK


def test_boxes_of_a_chain_with_alternating_trunks_stand_on_two_top_lines() -> None:
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    d.layout.profile(hide_unused_pins=True)
    with d.group("LOOP", "loop"):
        boxes = [d.device(f"J{i}", "DEMO-HSG-4F") for i in range(1, 8)]
        for a, b in pairwise(boxes):
            fr.series(a.x1[1], b.x1[3], wire=(BK, 0.5))
    built = fr.build(d, cabinet_document(cab))
    drawn = [s.outline for drawing in built.drawings.values() for s in drawing.symbols if s.outline is not None and s.outline.h > 8]
    assert len(drawn) == len(boxes)
    assert len({box.y for box in drawn}) == 2
