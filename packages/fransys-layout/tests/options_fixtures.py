"""The core options a stage test builds: the layout TOML, then what the tests need over it."""

import tomllib
from dataclasses import fields
from pathlib import Path
from typing import Any

import fransys_layout
from fransys_layout.core import MarkerBoxes, Options, Size

_NAMES = {f.name for f in fields(Options)}
_TABLE = tomllib.loads((Path(fransys_layout.__file__).parent / "layout.toml").read_text(encoding="utf-8"))["layout"]

_GRID = 8

# The core values these tests were recorded on; the house's layout.toml pairs N/S pins and
# leaves card pitch at the footprint (E4), which the core tests do not assume.
RECORDED: dict[str, Any] = {
    "tag_across_body": False,
    "marker_moved": frozenset({"footprint", "body", "keepout"}),
    "flip_turn": "R180",
    "driver_first": True,
    "arrow_sides": ("E", "W"),
    "marker_facing": {"E": "R0", "S": "R90", "W": "R180", "N": "R270"},
}


def _plain(value: object) -> object:
    """A TOML list as nested tuples."""
    return tuple(_plain(item) for item in value) if isinstance(value, list) else value


# el's facing views (`facing_views`): the rows keep the flags' room, so no end stands past the page
FACING: dict[str, Any] = {
    "marker_vertical": frozenset({"R90", "R270", "MR90", "MR270"}),
}


def tag_tables(box: MarkerBoxes) -> dict[str, Any]:
    """The `Options` tag fields of a fixture whose every tag prints its lines in the one `box`."""
    return {"tag_lines": frozendict({k: min(k, 2) if k < 3 else 1 for k in range(12)} | {0: 1}), "tag_table": frozendict({1: box, 2: box})}


def core_options(**given: Any) -> Options:
    """`Options` from the layout TOML keys that are `Options` fields, then `given`."""
    keys: dict[str, Any] = {k: _plain(v) for k, v in _TABLE.items() if k in _NAMES}
    keys["margin"] = Size(*keys["margin"])
    keys = {"wiring_grid": _GRID, **keys, **RECORDED, **FACING, **given}
    if (tag := keys.get("marker_boxes", {}).get((None, "tag"))) is not None:
        keys = {**tag_tables(tag), **keys}
    return Options(**dict[str, Any]({k: frozendict(v) if isinstance(v, dict) else v for k, v in keys.items()}))
