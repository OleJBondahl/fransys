"""A port's exit: its wire leaves one wiring grid along the port's facing."""

from .adapter import Direction
from .units import WIRING_GRID, Point

# Direction to the page step of one wiring grid, read from symdef's unit steps (layout-0657).
FACING_STEP = frozendict({d: (d.value[0] * WIRING_GRID, d.value[1] * WIRING_GRID) for d in Direction})


def port_exit(at: Point, facing: Direction, grids: int = 1) -> Point:
    """The point `grids` wiring grids out of the port at `at` along `facing` (its first leg)."""
    dx, dy = FACING_STEP[facing]
    return Point(x=at.x + dx * grids, y=at.y + dy * grids)
