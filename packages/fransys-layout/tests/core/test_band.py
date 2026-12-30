"""The band of a trunk: its lane lines (layout-0312)."""

from __future__ import annotations

import pytest

from fransys_layout.core.band import (
    arrow_hang,
    lane_line,
    lane_offset,
    lane_rows,
    lane_span,
    level_offset,
    trunk_room,
)
from fransys_layout.core.outputs import Trunk


@pytest.mark.parametrize("step", [4, 8])
@pytest.mark.parametrize("lanes", [0, 1, 2, 3, 4])
def test_the_band_helpers_equal_the_formulas_they_replace(lanes: int, step: int) -> None:
    for level in range(3):
        assert level_offset(lanes, level, step) == step * (lanes + level)
    for lane in range(5):
        assert lane_offset(lane, step) == lane * step


def test_a_lane_whose_leg_column_is_the_next_lanes_driver_column_takes_the_row_behind_it() -> None:
    """R505: lane 1 stands on the driver side of lane 0; an unrelated lane keeps its row."""
    assert lane_rows([(0, 20), (20, 40), (30, 50)]) == (1, 0, 2)
    assert lane_rows([(0, 20), (20, 40), (40, 60)]) == (2, 1, 0)
    assert lane_rows([(0, 20), (10, 40), None]) == (0, 1, 2)


@pytest.mark.parametrize("lanes", [1, 2, 3])
def test_a_lane_end_arrow_keeps_its_room_under_the_last_lane(lanes: int) -> None:
    """N2, R1719: an arrow of room 16 under the last lane hangs `arrow_hang` past the band; one inside the band hangs 0."""
    assert trunk_room(lanes, 8, pitch=8) == (8, lanes * 8)
    assert arrow_hang(lanes, 8, 16) == 8
    assert arrow_hang(lanes, 8, 4) == 0
    assert trunk_room(lanes, 8, arrow_hang(lanes, 8, 16), pitch=8) == (8, lanes * 8 + 8)


def test_a_trunk_stands_its_lanes_by_its_own_lane_count() -> None:
    one = Trunk("f", 1, 100, 40, 500, 1, 0, ((40, 500),), step=8)
    two = Trunk("f", 1, 100, 40, 500, 2, 0, ((40, 500), (80, 300)), step=8)
    assert lane_line(one, 0) == (40, 500, 100, (True, True))
    assert lane_line(two, 1) == (80, 300, 100 + lane_offset(lane_rows(two.lane_ends)[1], 8), (True, True))
    assert lane_span(one, 0, {0}, right=True) == 0
    assert lane_span(two, 1, {0, 1}, right=True) == 0
