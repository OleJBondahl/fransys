"""Field case: three fan starters under one breaker, each a bundle of three poles, draw within the study counts.
The bug: a bundle's three poles were drawn as crossing separate wires, and a source two pages from its loads cost references.
Fixed by el-0007 (SW8 row P7.2: 13 references or fewer, crossings under 9), bundle trunks drawn as lanes (render-0023)."""

import dataclasses

import fransys as fr
import fransys_el
from _drawn_pages import lanes_as_trunk
from _motor_feeder_case import feeder_counts, motor_feeder_case_drafts
from _page_drawings import page_drawings
from fransys_render import svg

from electrical_symbols import LIBRARY

MAX_REFERENCES = 13
CROSSINGS_BELOW = 9


def test_a_motor_feeder_with_bundles_draws_within_the_study_counts(monkeypatch) -> None:
    lanes_as_trunk(monkeypatch)
    result = fr.build(*motor_feeder_case_drafts())
    refs, crossings = feeder_counts(result)
    assert refs <= MAX_REFERENCES, (refs, crossings)
    assert crossings < CROSSINGS_BELOW, (refs, crossings)
    style = fransys_el.style(LIBRARY, muted="grey")
    trunks = [(drawing, wire) for drawing in page_drawings(result).values() for wire in drawing.wires if wire.style == "trunk"]
    assert trunks, "the feeder has bundle trunks"
    for drawing, wire in trunks:
        one = dataclasses.replace(drawing, symbols=(), wires=(wire,))
        assert svg(one, LIBRARY, style).count("<polyline") == 1


def test_the_feeder_pages_render_whole() -> None:
    result = fr.build(*motor_feeder_case_drafts())
    style = fransys_el.style(LIBRARY, muted="grey")
    for drawing in page_drawings(result).values():
        assert svg(drawing, LIBRARY, style)
