"""Layout's symdef layer (SB11, layout-0316): the one place `fransys_layout` reads symdef.

It measures a symbol once per allowed orientation, copies the fields into the core's plain
values and does no arithmetic of its own. The placement core stays on integers.
"""

from ._grid import side_direction, symdef_orientation
from .frame import frame_cell, frame_extent
from .markers import CUT_MARKER, CUT_MARKER_SLOT, fitted_marker, fitted_marker_views, marker_rule, marker_views
from .outline import outline_room
from .shape import LibrarySymbol, Shape, SymbolLibrary, library_symbol, ports_at_one_node, repeated, stretched_body, symbol_shape
from .slots import ink_boxes, measured_slots
from .text import label_sizes, line_pitch, text_room_on, text_width_g
from .views import Ask, Views, symbol_views, turned_view

__all__ = (
    "CUT_MARKER",
    "CUT_MARKER_SLOT",
    "Ask",
    "LibrarySymbol",
    "Shape",
    "SymbolLibrary",
    "Views",
    "fitted_marker",
    "fitted_marker_views",
    "frame_cell",
    "frame_extent",
    "ink_boxes",
    "label_sizes",
    "library_symbol",
    "line_pitch",
    "marker_rule",
    "marker_views",
    "measured_slots",
    "outline_room",
    "ports_at_one_node",
    "repeated",
    "side_direction",
    "stretched_body",
    "symbol_shape",
    "symbol_views",
    "symdef_orientation",
    "text_room_on",
    "text_width_g",
    "turned_view",
)
