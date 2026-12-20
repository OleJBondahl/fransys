"""Geometry layer: units, boxes, the facing sides and text metrics."""

from .adapter import Direction, text_width_g
from .errors import LayoutError
from .exits import FACING_STEP, port_exit
from .flow import flow
from .follow import follow
from .legs import legs
from .meet import Span, contains_point, meets
from .units import (
    WIRING_GRID,
    Point,
)

__all__ = (
    "FACING_STEP",
    "WIRING_GRID",
    "Direction",
    "LayoutError",
    "Point",
    "Span",
    "contains_point",
    "flow",
    "follow",
    "legs",
    "meets",
    "port_exit",
    "text_width_g",
)
