"""The one side table: the clockwise order N E S W and the unit step of each side.

Turning a side and the step it points along all read this table (layout-0306).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .values import Side

# Insertion order is clockwise from north; y grows down, so N steps towards smaller y.
SIDE_STEP: frozendict[Side, tuple[int, int]] = frozendict({"N": (0, -1), "E": (1, 0), "S": (0, 1), "W": (-1, 0)})
VERTICAL: frozenset[Side] = frozenset(side for side, (dx, _) in SIDE_STEP.items() if dx == 0)  # N and S: a marker box above or below


def step_out(side: Side, x: int, y: int, length: int) -> tuple[int, int]:
    """The point `length` out from (x, y) along `side`: a stub's end, a marker box's stand."""
    dx, dy = SIDE_STEP[side]
    return x + dx * length, y + dy * length


# A box pin on DRIVE_SIDE drives its net (y grows down); the pins that feed it are on FEED_SIDE (R2761).
DRIVE_SIDE: Side = "S"
FEED_SIDE: Side = next(side for side in VERTICAL if side != DRIVE_SIDE)
