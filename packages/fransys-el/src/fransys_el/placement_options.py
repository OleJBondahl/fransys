"""The conventions the builder needs and `Options` lacks, and the options it passes on (E4)."""

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any, cast

from electrical_symbols import G_PER_MODULE, MARKER_FACING
from fransys_layout.core import Options, Size
from fransys_layout.symbols import outline_room

from .placement_forms import TRUNK_FORMS
from .placement_syms import PLAIN
from .placement_views import MARKER_MIRRORS

if TYPE_CHECKING:
    from collections.abc import Mapping

    from electrical_symbols import Library
    from fransys_model.layout import SheetFormat

__all__ = ["Conventions", "house_conventions", "options", "sheet_area"]

#: The `[layout]` keys `house_conventions` takes for itself; every other key is an `Options` field.
GENERAL = ("step", "pad", "end_bias", "label")


def _plain(value: object) -> object:
    """A TOML list (or the tuple the settings freeze it to) as nested tuples."""
    if isinstance(value, list | tuple):
        return tuple(_plain(item) for item in value)
    return value


def core_options(layout: Mapping[str, object], wiring_grid: int) -> Options:
    """The core options of the `[layout]` table of the settings (SETTINGS ST1, R319.5).

    The table holds every number; a key `Options` does not know raises. The powers, the flip turn
    and the sides are the placement's own conventions (E4).
    """
    keys = {key: _plain(value) for key, value in layout.items()}
    keys["margin"] = Size(*cast("tuple[int, int]", keys["margin"]))
    return Options(
        **cast("dict[str, Any]", keys),
        wiring_grid=wiring_grid,
        flip_turn=PLAIN[1],  # the turn that flips a chain cell
        driver_first=True,
        bundle_direction=True,
        tag_across_body=True,  # rule row REFERENCE-PAIR
        trunk_forms=TRUNK_FORMS,
        arrow_sides=("E", "W"),
        marker_facing=cast("Any", MARKER_FACING),
        marker_mirrors=MARKER_MIRRORS,
        marker_moved=frozenset({"footprint", "body", "keepout"}),  # the keeps a room grant moves; every other keep stays where the slot meets it
    )


@dataclass(frozen=True, slots=True)
class Conventions:
    """Text values for the placement symbols and the core options."""

    options: Options
    text_height: int
    area: Size
    end_bias: Mapping[str, int]
    label: Mapping[str, object]
    tints: tuple[str, ...]


def options(conventions: Conventions, library: Library, titles: Mapping[str, str] | None = None) -> Options:
    """The core options of `conventions`: the lane step is `library.grid.wire_pitch` (Ruling 62).

    The unit frame's room is read from `library` (layout-0316, R900); `titles` maps each frame to its title text.
    """
    chosen = replace(conventions.options, wiring_grid=library.grid.wire_pitch)
    room = chosen.outline or outline_room(library)
    return replace(chosen, outline=replace(room, titles=outline_room(library, titles).titles) if titles is not None else room)


def sheet_area(sheet: SheetFormat) -> Size:
    """The content box of `sheet` in G: its content mm over one grid division (the page and the solve area)."""
    per_mm = G_PER_MODULE / sheet.module_mm
    return Size(int(sheet.content_width_mm * per_mm), int(sheet.content_height_mm * per_mm))


def house_conventions(layout: Mapping[str, object], library: Library, *, text_height: int, sheet: SheetFormat, tints: tuple[str, ...]) -> Conventions:
    """The house conventions: the text values and core options Fransys draws with.

    `text_height` is the profile's text room in G (`text_room_on`) and `sheet` the schematic page's format,
    whose content box in G is `Conventions.area`; the facade passes both. `tints` are the net-reference fills in slot order (`[look] ref_tints`).

    `GENERAL` names the table's own keys; the rest are `Options`. Each size, gap and weight the layout core reads is one key
    of `fransys_layout/layout.toml`: the core types none.
    """
    rest = {key: value for key, value in layout.items() if key not in GENERAL}
    return Conventions(
        core_options(rest, library.grid.wire_pitch),
        text_height=text_height,
        area=sheet_area(sheet),
        end_bias=cast("Mapping[str, int]", layout["end_bias"]),
        label=cast("Mapping[str, object]", layout["label"]),
        tints=tints,
    )
