"""The page step of one wiring grid along a port's facing."""

from .adapter import Direction
from .units import WIRING_GRID

# Direction to the page step of one wiring grid, read from symdef's unit steps (layout-0657).
FACING_STEP = frozendict({d: (d.value[0] * WIRING_GRID, d.value[1] * WIRING_GRID) for d in Direction})
