"""The marker symbol's keep-out box at each orientation, set once on the core's options."""

from typing import TYPE_CHECKING, Literal

from symdef import fitted_symbol, measure

from ._grid import ORIENTATIONS, symdef_orientation, to_box
from .shape import stretched_body

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from symdef import Library

    from fransys_layout.core.values import Box, Orientation

    from .shape import LibrarySymbol

__all__ = (
    "CUT_MARKER",
    "CUT_MARKER_SLOT",
    "fitted_marker",
    "fitted_marker_views",
    "marker_rule",
    "marker_views",
)

CUT_MARKER = "cut-marker"
"""The es symbol that ends a cut line."""
CUT_MARKER_SLOT = "partner"
"""The text slot of the cut marker."""


def marker_views(symbol: LibrarySymbol, library: Library, orientations: Sequence[Orientation] = ORIENTATIONS) -> Mapping[Orientation, Box]:
    """`symbol`'s keep-out box at each of `orientations`, the eight unless the caller reads fewer (SB4, layout-0305)."""
    return {o: to_box(measure(symbol, symdef_orientation(o), library).keepout) for o in orientations}


def fitted_marker_views(
    symbol: LibrarySymbol, slot: str, text: str, library: Library, orientations: Sequence[Orientation] = ORIENTATIONS
) -> Mapping[Orientation, Box]:
    """`symbol`'s keep-out box at each of `orientations` once its `slot` is stretched to hold `text`.

    A text that fits asks for nothing, so the boxes equal `marker_views` (D95).
    """
    return marker_views(fitted_marker(symbol, slot, text, library), library, orientations)


def fitted_marker(symbol: LibrarySymbol, slot: str, text: str, library: Library) -> LibrarySymbol:
    """`symbol` stretched by symdef so its `slot` holds `text`, as placement measures it (D95).

    A drawn marker's ports are read from it (R430.1); a text that fits asks for nothing.
    """
    return fitted_symbol(symbol, {slot: text}, library, 1.0)


def marker_rule(
    symbol: LibrarySymbol,
    orient: Orientation,
    size: tuple[int, int],
    library: Library,
    *,
    along: bool,
) -> tuple[tuple[tuple[Literal["x", "y"], int], ...], Box]:
    """The marker rule: (stretch, body box about the origin) of a drawn marker (R543, R450.3, R1582).

    A marker along the wire (`along`) stretches to the height of `size` on y, then its width on x; one across it
    to its width on x, then its height on y: a text of several lines gives a box that many lines tall.
    """
    width, height = size
    stretch: tuple[tuple[Literal["x", "y"], int], ...] = (("y", height), ("x", width)) if along else (("x", width), ("y", height))
    return stretch, stretched_body(symbol, orient, dict(stretch), library)
