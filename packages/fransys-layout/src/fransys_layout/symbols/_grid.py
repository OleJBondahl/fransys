"""Plain values from symdef's grid values: field copies, and a reach grown outward to the grid (R1693).

Also the one compass conversion (layout-0657): symdef's `Direction` and `Orientation` are the compass
outside the model and the core; a model `Side` and a core `Side` literal convert here, once.
"""

from typing import cast, get_args

from symdef import Direction, GridBox
from symdef import Orientation as SymdefOrientation

from fransys_layout.core import grid_out
from fransys_layout.core.values import Box, Orientation, Side
from fransys_model.layout import Side as ModelSide

__all__ = (
    "ORIENTATIONS",
    "side_direction",
    "symdef_orientation",
    "to_box",
    "to_reach",
)

ORIENTATIONS = cast("tuple[Orientation, ...]", get_args(Orientation))
_DIRECTION = frozendict({**{s: Direction[s] for s in get_args(Side)}, **{s: Direction[s.name] for s in ModelSide}})
_ORIENTATION = frozendict({o: SymdefOrientation[o] for o in ORIENTATIONS})


def to_box(grid: GridBox) -> Box:
    """The core `Box` of a measured box, in the same grid divisions."""
    return Box(grid.min.x, grid.min.y, grid.width, grid.height)


def to_reach(grid: GridBox, pitch: int) -> Box:
    """The core `Box` of a keep-out, grown to whole `pitch` cells by core `grid_out`: layout reads a reach only on the grid (R1693)."""
    return grid_out(to_box(grid), pitch)


def side_direction(side: Side | ModelSide) -> Direction:
    """Symdef's `Direction` of a core side literal or a model `Side`."""
    return _DIRECTION[side]


def symdef_orientation(orient: Orientation) -> SymdefOrientation:
    """Symdef's `Orientation` of a core orientation literal."""
    return _ORIENTATION[orient]
