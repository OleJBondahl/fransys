"""Electrical graphical symbols as data, drawn after the conventions of IEC 60617."""

from symdef import LIBRARY_VERSION as _SYMDEF_LIBRARY_VERSION
from symdef import Library, SymdefError

from electrical_symbols._library import LIBRARY
from electrical_symbols._version import LIBRARY_VERSION
from electrical_symbols.box_ports import (
    G_PER_MODULE,
    GENERIC_BOX_KEY,
    NORTH,
    PORT_PITCH_G,
    SOUTH,
    WIRING_GRID,
    default_order,
    default_sides,
    is_connector_marking,
    is_generic_box,
    marking_slot,
)
from electrical_symbols.bridge_mark import BridgePiece, bridge_mark, bridge_mark_room
from electrical_symbols.drawn_symbol import box_marking_widths, drawn_slots, drawn_symbol
from electrical_symbols.em_heights import em_heights
from electrical_symbols.errors import SymbolsError
from electrical_symbols.extend import extend, own_set
from electrical_symbols.font_files import font_dir
from electrical_symbols.generic_box import box_pitch, generic_box, port_rooms, with_mating_ports
from electrical_symbols.marker_keys import (
    MARKER_FACING,
    MARKER_SLOT,
    MARKER_TURN_FACING,
    MARKER_TURNED,
    marker_symbol,
)
from electrical_symbols.mating_port import is_mating_port
from electrical_symbols.natural import Natural, natural
from electrical_symbols.power_symbols import power_symbol_key
from electrical_symbols.sheet import (
    frame_border,
    frame_strip,
    slot_box_mm,
    slot_room,
    slot_widths,
)
from electrical_symbols.sheet_title import (
    TITLE_BLOCK_MIN_BAND_MM,
    TITLE_BLOCK_MIN_WIDTH_MM,
    TitleBlock,
    notice_table,
    title_block,
    title_logo,
)

__all__ = [
    "GENERIC_BOX_KEY",
    "G_PER_MODULE",
    "LIBRARY",
    "LIBRARY_VERSION",
    "MARKER_FACING",
    "MARKER_SLOT",
    "MARKER_TURNED",
    "MARKER_TURN_FACING",
    "NORTH",
    "PORT_PITCH_G",
    "SOUTH",
    "TITLE_BLOCK_MIN_BAND_MM",
    "TITLE_BLOCK_MIN_WIDTH_MM",
    "WIRING_GRID",
    "BridgePiece",
    "Library",
    "Natural",
    "SymbolsError",
    "SymdefError",
    "TitleBlock",
    "box_marking_widths",
    "box_pitch",
    "bridge_mark",
    "bridge_mark_room",
    "default_order",
    "default_sides",
    "drawn_slots",
    "drawn_symbol",
    "em_heights",
    "extend",
    "font_dir",
    "frame_border",
    "frame_strip",
    "generic_box",
    "is_connector_marking",
    "is_generic_box",
    "is_mating_port",
    "library_version",
    "marker_symbol",
    "marking_slot",
    "natural",
    "notice_table",
    "port_rooms",
    "power_symbol_key",
    "slot_box_mm",
    "slot_room",
    "slot_widths",
    "title_block",
    "title_logo",
    "with_mating_ports",
]


def library_version(library: Library = LIBRARY) -> str:
    """Both packages' versions, one string: `"electrical-symbols <v> / symdef <v>"`.

    The one home for this string (decision D40); layout and render re-use it. A `library` that
    `extend` added a set to appends `" + <its standard> <12 hex of its symbols' hash>"`.
    """
    return f"electrical-symbols {LIBRARY_VERSION} / symdef {_SYMDEF_LIBRARY_VERSION}{own_set(library, LIBRARY.standard)}"
