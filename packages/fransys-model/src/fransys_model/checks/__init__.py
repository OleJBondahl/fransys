"""Domain validators: engineering checks that return `Finding`s, never raise (kernel-model.md)."""

from typing import TYPE_CHECKING

from .cables import check_cables
from .colours import check_colours
from .connectivity import check_connectivity
from .documents import check_documents, check_export_names
from .earth import check_earth
from .harness_holds_plc_module import check_harness_holds_plc_module
from .harness_without_tag import check_harness_without_tag
from .mates_disabled import check_mates_disabled
from .name_keys import check_equal_names
from .part_conformance import check_part_conformance
from .part_library import check_part_library
from .plc import check_plc, check_plc_names, check_plc_wiring, check_signal_wiring
from .potential_without_supply import check_potential_without_supply
from .rails import check_rails
from .ratings import check_ratings
from .ratings_breaking import check_breaking
from .ratings_current import check_load_draw, check_ratings_current
from .revisions import check_revisions
from .scaling import check_scaling
from .strip_without_tag import check_strip_without_tag
from .structure import check_structure
from .supplies import check_supplies
from .terminal_point_capacity import check_terminal_point_capacity
from .terminal_two_pins import check_terminal_two_pins
from .units import check_units
from .wire_on_two_harnesses import check_wire_on_two_harnesses

if TYPE_CHECKING:
    from collections.abc import Callable

    from fransys_model.kernel import Finding, Model

ALL_VALIDATORS: tuple[Callable[[Model], tuple[Finding, ...]], ...] = (
    check_structure,
    check_part_conformance,
    check_part_library,
    check_connectivity,
    check_cables,
    check_colours,
    check_earth,
    check_harness_without_tag,
    check_harness_holds_plc_module,
    check_wire_on_two_harnesses,
    check_strip_without_tag,
    check_plc,
    check_plc_wiring,
    check_plc_names,
    check_signal_wiring,
    check_scaling,
    check_units,
    check_supplies,
    check_ratings,
    check_ratings_current,
    check_load_draw,
    check_breaking,
    check_revisions,
    check_documents,
    check_export_names,
    check_equal_names,
    check_potential_without_supply,
    check_rails,
    check_mates_disabled,
    check_terminal_point_capacity,
    check_terminal_two_pins,
)

__all__ = [
    "ALL_VALIDATORS",
    "check_breaking",
    "check_cables",
    "check_colours",
    "check_connectivity",
    "check_documents",
    "check_earth",
    "check_equal_names",
    "check_export_names",
    "check_harness_holds_plc_module",
    "check_harness_without_tag",
    "check_load_draw",
    "check_mates_disabled",
    "check_part_conformance",
    "check_part_library",
    "check_plc",
    "check_plc_names",
    "check_plc_wiring",
    "check_potential_without_supply",
    "check_rails",
    "check_ratings",
    "check_ratings_current",
    "check_revisions",
    "check_scaling",
    "check_signal_wiring",
    "check_strip_without_tag",
    "check_structure",
    "check_supplies",
    "check_terminal_point_capacity",
    "check_terminal_two_pins",
    "check_units",
    "check_wire_on_two_harnesses",
]
