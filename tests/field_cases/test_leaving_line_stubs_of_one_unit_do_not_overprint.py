"""Field case: the stubs of cables leaving one unit's box printed over each other.
The bug: every leaving line ran the same length and ended in a stub text, so the stub texts sat in one row, over each other.
Fixed by layout-0256: stubs whose boxes meet stand in a staircase. They stand on the unit's page; the parent page wires to the replica (R6179)."""

from itertools import pairwise
from typing import TYPE_CHECKING, Any

import fransys as fr
import pytest
from _cabinet_design import cabinet_design
from _drawn_pages import drawn_pages, markers_in, ref_texts
from _model_build_cover import cabinet_document

from electrical_symbols import MARKER_SLOT
from fransys_layout.core import Box as CoreBox
from fransys_layout.core import through
from fransys_layout.core.geometry import overlaps

_CABLES = 3


@pytest.fixture(scope="module")
def built() -> fr.BuildResult:
    return fr.build(cabinet_design(_CABLES), cabinet_document("demo-outer"))


def _box(marker: DrawnSymbol) -> Box:
    """The box as drawn: the ink of the marker's reference text, whichever way the arrow faces."""
    return next(box for slot, box in marker.slot_ink if slot == MARKER_SLOT)


def _stubs(built: fr.BuildResult) -> list[tuple[Any, DrawnSymbol]]:
    """Each leaving-line stub of the unit's page as `(page, marker)`: the stubs that name the unit's modules `-U1-M*`."""
    return [(page, m) for page, drawing in drawn_pages(built.model).items() for m in markers_in(drawing) if "-U1-M" in ref_texts(m)[0]]


def test_the_parent_page_wires_each_leaving_core_to_the_replica(built: fr.BuildResult) -> None:
    pages = drawn_pages(built.model).values()
    ends = [ref_texts(m)[0] for drawing in pages for m in markers_in(drawing) if "-CSC-" in ref_texts(m)[0]]
    assert ends == []
    assert any(t.text.startswith("-CSC-DI") for drawing in pages for t in drawing.texts), "the replica must stand"
    stubs = _stubs(built)
    assert len(stubs) == _CABLES * 4, "the unit's page keeps four stubs a cable"
    assert len({page for page, _ in stubs}) == 1


def test_no_two_stub_boxes_meet(built: fr.BuildResult) -> None:
    boxes = [_box(m) for _, m in _stubs(built)]
    assert len(boxes) == _CABLES * 4, "the check would pass over nothing"
    meeting = [(a, b) for n, a in enumerate(boxes) for b in boxes[n + 1 :] if overlaps(a, b)]
    assert meeting == []


def test_no_line_runs_through_a_stub_box(built: fr.BuildResult) -> None:
    stubs = _stubs(built)
    assert len(stubs) == _CABLES * 4, "the check would pass over nothing"
    hits = [
        (page, box)
        for page, drawing in drawn_pages(built.model).items()
        for line in drawing.wires
        for stub_page, m in stubs
        if stub_page == page and (m.x, m.y) not in (line.points[0], line.points[-1])
        for box in [_box(m)]
        for a, b in pairwise(line.points)
        if through(a, b, CoreBox(box.x, box.y, box.w, box.h), (), ())
    ]
    assert hits == []


if TYPE_CHECKING:
    from fransys_layout.core.values import Box
    from fransys_layout.drawing import DrawnSymbol


# OVERLAP: a looks finding of this file's builds, on KI-1380 (R3557).
