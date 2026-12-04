"""`port_exit`: a port's wire leaves one wiring grid along its facing (route.md 6.5, rule table)."""

import pytest

from fransys_layout.geometry import WIRING_GRID, Direction, Point, port_exit


@pytest.mark.parametrize(
    ("facing", "grids", "expected"),
    [
        (Direction.N, 1, Point(x=40, y=24 - WIRING_GRID)),
        (Direction.S, 1, Point(x=40, y=24 + WIRING_GRID)),
        (Direction.E, 1, Point(x=40 + WIRING_GRID, y=24)),
        (Direction.W, 1, Point(x=40 - WIRING_GRID, y=24)),
        (Direction.W, 3, Point(x=40 - 3 * WIRING_GRID, y=24)),
    ],
)
def test_a_port_exit_stands_the_stated_grids_out_along_its_facing(facing: Direction, grids: int, expected: Point) -> None:
    """Hand-made values for all four facings, and for three grids out."""
    assert port_exit(Point(x=40, y=24), facing, grids) == expected
