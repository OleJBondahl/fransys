"""Layout units: the integer grid every stage, engine and record works in.

The symbol libraries draw in module units (M = 2.5 mm) on a 0.125 M drawing grid. The
layout unit is the grid unit `G = M/8`, so every library coordinate is an exact integer.
x grows right, y grows down, and a page origin is the top left of its content box.
"""

from electrical_symbols import WIRING_GRID
from fransys_layout.core.values import Box
from fransys_model.kernel import register_value_class, value

__all__ = ("WIRING_GRID", "Point")  # `WIRING_GRID` is re-exported by `fransys_layout.geometry`

register_value_class(Box)  # the one core Box, kw-less, so `@value` classes may hold it (R5277)


@value
class Point:
    """A position in grid units."""

    x: int
    y: int
