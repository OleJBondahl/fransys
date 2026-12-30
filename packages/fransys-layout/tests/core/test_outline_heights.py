import pytest

from fransys_layout.core.annex_values import AnnexBox
from fransys_layout.core.outline import unit_hulls
from fransys_layout.core.outputs import PagePlacement, Placements
from fransys_layout.core.route_labels import _by_height
from fransys_layout.core.values import Box, Facts, Hints, PlacementProblem

from .test_outline import _AREA, _ROOM, _opts, _placed


@pytest.mark.rule("UNIT-OUTLINE")
@pytest.mark.parametrize(("low", "z", "boxes"), [(108, 300, [64, 200]), (108, 60, []), (100, 300, [])])
def test_a_frame_split_by_height_holds_each_members_tag_where_it_has_room(low, z, boxes):
    page = PagePlacement(1, (_placed("a", 100, 100), _placed("b", 200, low), _placed("z", z, 100, 20)), (), (), (), ())
    problem = PlacementProblem(_AREA, (), (), Facts(far_ends=()), Hints(frames=(("u", frozenset("ab")),)))
    options = _opts(outline=_ROOM)
    ((frame,), _) = unit_hulls(Placements((page,)), problem, options)
    parts = _by_height(frame, page, problem, options, [AnnexBox("a", 1, Box(72, 110, 24, 8), "TL", turned=False)])
    assert [o.box.x for o in parts] == boxes
