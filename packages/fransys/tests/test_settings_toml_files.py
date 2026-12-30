"""The shipped TOML settings hold today's constant values (settings spec ST1, ST2)."""

import tomllib
from dataclasses import fields
from pathlib import Path
from typing import Any

import fransys

import fransys_layout
from fransys_layout.core import Options

# Options fields with no TOML home yet: no home, a nested dataclass, a callable or None.
LEFT_OUT = {
    "flip_turn",
    "driver_first",
    "bundle_direction",
    "tag_across_body",
    "trunk_forms",
    "arrow_sides",
    "wiring_grid",
    "outline",
    "untitled",
    "stub_lines",
    "stub_table",
    "marker_boxes",
    "tag_lines",
    "tag_table",
    "marker_vertical",
    "marker_facing",
    "marker_moved",
    "marker_mirrors",
}
# The general `[layout]` keys the el conventions take: text values (R338 phase 2).
GENERAL = {"step", "pad", "end_bias", "label"}
LAYOUT_VALUES = {
    "step": 8,
    "pad": 2,
    "end_bias": {"SUPPLY": -1, "GROUND": 1, "PE": 1},
    "label": {
        "far_rung": False,
        "beside_upright": False,
        "group": {"terminal": {"far_rung": True}},
        "special": {"point_text": {"beside_upright": True}},
    },
    "margin": [16, 16],
    "wire_min": 8,
    "box_gap": 8,
    "column_gap_min": 8,
    "parallel_pitch": 48,
    "row_gap": 24,
    "box_pins": "spread",
    "min_fill": 0.25,
    "exact_order_limit": 12,
    "exact_order_nodes": 50000,
    "card_edges": ["N", "S"],
    "w_tag": 1.0,
    "w_arrow": 0.5,
    "w_ref": 3.0,
    "w_p": 2.0,
    "w_f": 1.0,
    "w_row": 0.05,
    "w_violation": 1000000.0,
    "bend_penalty": 19,
    "crossing_penalty": 64,
    "column_wire_lanes": 3,
    "jog_lanes": 2,
    "spare_cells": 3,
    "reroute_rounds": 4,
    "share_penalty": 64,
    "history_step": 16,
    "ripup_worst": 3,
    "label_moves": 2,
    "label_recut_limit": 5,
    "recut_limit": 10,
    "route_fallback_rounds": 10,
    "solve_rounds": 3,
    "widen_rounds_limit": 50,
    "corner_order": ["TL", "BL", "TR", "BR"],
    "label_gap": 8,
    "mark_gap": 2,
    "top_headroom_lanes": 3,
    "bottom_headroom_lanes": 1,
    "end_bias_weight": 3,
    "anchor_weight": 1000000,
    "boxpin_weight": 6,
}


def test_layout_toml_holds_todays_values() -> None:
    """Every `[layout]` value is today's: a moved value is a visible change and needs its Rule."""
    path = Path(fransys_layout.__file__).parent / "layout.toml"
    assert tomllib.loads(path.read_text(encoding="utf-8")) == {
        "layout": LAYOUT_VALUES,
        "profile": {
            "marker_padding": 2,
            "route_turn_penalty": 4,
            "route_crossing_penalty": 16,
            "cable_end_row": 2,
            "cable_box_least": 4,
            "overview_row_gap": 3,
            "overview_track_pitch": 2,
            "page_pad": 2,
        },
    }


def test_layout_toml_keys_are_options_fields() -> None:
    """Every key of `layout.toml` is an `Options` field, and every size field has a key."""
    keys = set(tomllib.loads((Path(fransys_layout.__file__).parent / "layout.toml").read_text(encoding="utf-8"))["layout"])
    names = {f.name for f in fields(Options)}
    assert keys - names == GENERAL
    keys -= GENERAL
    assert keys <= names
    assert names - keys == LEFT_OUT


def _table(name: str) -> dict[str, Any]:
    """One table of the shipped `settings.toml`."""
    path = Path(fransys.__file__).parent / "settings.toml"
    return tomllib.loads(path.read_text(encoding="utf-8"))[name]


def test_reference_toml_holds_todays_values() -> None:
    expected = {
        "page_prefix": "p",
        "cell_sep": ":",
    }
    assert _table("reference") == expected


def test_frame_toml_holds_todays_values() -> None:
    expected = {"row_labels": "letters", "column_labels": "numbers", "row_order": "top_down"}
    assert _table("frame") == expected


def test_stub_toml_holds_todays_values() -> None:
    expected = {"arrow_in": "←", "arrow_out": "→", "port_sep": ":", "port_join": " "}
    assert _table("stub") == expected


def test_wire_label_toml_holds_todays_values() -> None:
    expected = {"separator": " ", "show_ends": True}
    assert _table("wire_label") == expected


def test_title_block_toml_holds_todays_values() -> None:
    expected = {
        "fields": [
            "title",
            "number",
            "revision",
            "revision_date",
            "customer",
            "author",
            "page_title",
            "scope",
            "page",
        ],
        "band_mm": 20.0,
        "centre_gap_mm": 3.125,
        "label_height_mm": 1.8,
        "value_height_mm": 2.5,
    }
    assert _table("title_block") == expected


def test_revision_table_toml_holds_todays_values() -> None:
    expected = {
        "columns": ["revision", "date", "description", "created", "checked", "approved"],
        "description_mm": 120.0,
    }
    assert _table("revision_table") == expected


def test_revision_toml_holds_todays_values() -> None:
    expected = {
        "date_format": "YYYY-MM-DD",
        "initials_required": True,
        "format": "{version}.{revision}",
    }
    assert _table("revision") == expected


def test_export_toml_holds_todays_values() -> None:
    expected = {
        "reports": ["bom", "plc", "wires", "designations", "cables", "cores"],
        "name_join": "-",
        "version_sign": "-v",
        "ref_sign": "-",
        "data_dir": "data",
        "data_suffixes": [".csv", ".json", ".xml"],
        "page_svgs": False,
        "svg_dir": "svg",
        "page_dxf": False,
        "dxf_dir": "dxf",
        "page_sign": "p",
        "csv_delimiter": ",",
        "csv_encoding": "utf-8",
        "csv_quoting": "minimal",
        "csv_newline": "\n",
        "hide_pe": False,
        "device_caption": False,
    }
    assert _table("export") == expected


def test_designation_toml_holds_todays_values() -> None:
    assert _table("designation") == {"number_start": 1}


def test_words_toml_holds_todays_values() -> None:
    expected = {
        "drawn_in_full_in": "drawn in full in",
        "interlock": "interlock",
        "side_a": "Side A",
        "side_b": "Side B",
        "wire_from": "from",
        "pin": "Pin",
        "designation": "Designation",
        "mpn": "MPN",
        "description": "Description",
        "cores": "Cores",
        "cross_section": "Cross-section",
        "length_mm": "Length mm",
        "ends": "Ends",
        "spare": "spare",
        "signal_di": "DI",
        "signal_do": "DO",
        "signal_ai_ma": "AI (mA)",
        "signal_ai_v": "AI (V)",
        "signal_ao_ma": "AO (mA)",
        "signal_ao_v": "AO (V)",
        "signal_rtd": "RTD",
        "signal_tc": "TC",
        "signal_relay_do": "DO (relay)",
        "no": "NO",
        "nc": "NC",
        "title": "Title",
        "number": "Number",
        "revision": "Revision",
        "revision_date": "Revision date",
        "customer": "Customer",
        "author": "Author",
        "page_title": "Page title",
        "scope": "Scope",
        "page": "Page",
        "block_diagram": "Block diagram",
        "schematic": "Schematic",
        "harness_drawing": "Harness drawing",
        "cover": "Cover",
        "notes": "Notes",
        "pages": "Pages",
        "contents": "Contents",
        "plc_list": "PLC list",
        "terminal_list": "Terminal list",
        "connector_list": "Connector list",
        "wire_label_list": "Wire label list",
        "designation_list": "Designation list",
        "cable_list": "Cable list",
        "core_list": "Core list",
        "parts_list": "Parts list",
        "continued": "(cont.)",
        "unknown": "unknown",
        "range_word": "to",
        "and_word": "and",
        "more_word": "more",
        "list_join": ", ",
        "bullet": "• ",
        "numbered": "{i}. ",
        "ellipsis": "…",
        "bridge": "Bridge",
        "ring_sheet": "Ring-out",
        "ring_no": "No",
        "ring_type": "Type",
        "ring_wire": "Wire",
        "ring_core": "Core",
        "ring_from": "From",
        "ring_to": "To",
        "ring_label": "Wire / core",
        "ring_colour": "Colour",
        "ring_mm2": "mm²",
        "ring_drawing": "Drawing",
        "ring_status": "Status",
        "ring_ok": "OK",
        "ring_wrong": "Wrong",
        "ring_untested": "Not tested",
        "ring_found": "Found instead",
        "ring_comment": "Comment",
        "ring_extra": "Found, not on drawing",
        "date": "Date",
        "created": "Created",
        "checked": "Checked",
        "approved": "Approved",
        "csv_designation": "designation",
        "head_group": "Group",
        "csv_group": "group",
        "head_index": "Index",
        "csv_index": "index",
        "csv_internal_ends": "side_a",
        "csv_external_ends": "side_b",
        "head_bridged_run": "Bridged run",
        "csv_bridged_run": "bridged_run",
        "csv_feed_through": "feed_through",
        "csv_pin": "pin",
        "head_channel_name": "Channel name",
        "csv_channel_name": "channel_name",
        "head_signal": "Signal",
        "csv_signal": "signal",
        "head_signal_name": "Signal name",
        "head_plc_description": "Description",
        "csv_plc_description": "description",
        "csv_signal_name": "signal_name",
        "head_wired_to": "Wired to",
        "csv_wired_to": "wired_to",
        "head_mpn": "Mpn",
        "csv_mpn": "mpn",
        "head_revision": "Revision",
        "csv_revision": "revision",
        "head_manufacturer": "Manufacturer",
        "csv_manufacturer": "manufacturer",
        "csv_description": "description",
        "head_count": "Count",
        "csv_count": "count",
        "head_designations": "Designations",
        "csv_designations": "designations",
        "head_supplier_part_number": "Supplier part number",
        "csv_supplier_part_number": "supplier_part_number",
        "head_from": "From",
        "head_to": "To",
        "csv_to": "to",
        "head_colour": "Colour",
        "csv_colour": "colour",
        "head_cross_section_mm2": "Cross-section mm2",
        "csv_cross_section_mm2": "cross_section_mm2",
        "head_label": "Label",
        "csv_label": "label",
        "head_reference": "Reference",
        "csv_reference": "reference",
        "head_style": "Style",
        "csv_style": "style",
        "head_pincount": "Pincount",
        "csv_pincount": "pincount",
        "head_gender": "Gender",
        "csv_gender": "gender",
        "csv_marking": "marking",
        "head_net": "Net",
        "csv_net": "net",
        "csv_name": "name",
        "head_mate": "Mate",
        "csv_mate": "mate",
        "csv_ends": "ends",
        "head_core_count": "Core count",
        "csv_core_count": "core_count",
        "csv_length_mm": "length_mm",
        "head_from_label": "From label",
        "csv_from_label": "from_label",
        "head_to_label": "To label",
        "csv_to_label": "to_label",
        "head_pairs": "Pairs",
        "csv_pairs": "pairs",
        "head_cable": "Designation",
        "csv_cable": "cable",
        "head_core": "Core",
        "csv_core": "core",
        "head_type": "Type",
        "csv_type": "type",
        "head_pin_a": "Pin",
        "csv_pin_a": "pin_a",
        "head_pin_b": "Pin",
        "csv_pin_b": "pin_b",
        "head_pair": "Pair",
        "csv_pair": "pair",
        "head_end_a": "From",
        "csv_end_a": "end_a",
        "head_end_b": "To",
        "csv_end_b": "end_b",
        "head_note": "Note",
        "csv_note": "note",
    }
    assert _table("words") == expected


def test_lists_toml_holds_the_ruled_lists_and_pdf_columns() -> None:
    lists = _table("lists")
    assert list(lists) == [
        "terminal",
        "plc",
        "bom",
        "wires",
        "designations",
        "connectors",
        "cables",
        "contents",
        "cores",
        "nets",
    ]
    assert {n: t["pdf_columns"] for n, t in lists.items() if "pdf_columns" in t} == {
        "terminal": ["designation", "group", "index", "internal_ends", "external_ends"],
        "cables": [
            "designation",
            "mpn",
            "description",
            "core_count",
            "cross_section",
            "length_mm",
            "from_label",
            "to_label",
        ],
        "connectors": ["marking", "net", "mate", "ends"],
        "cores": ["cable", "type", "core", "pair", "end_a", "pin_a", "end_b", "pin_b", "note"],
    }


def test_every_list_column_names_words_that_exist() -> None:
    words = _table("words")
    for name, table in _table("lists").items():
        for column in table["columns"]:
            assert set(column) == {"field", "pdf", "csv"}, name
            assert column["pdf"] in words, (name, column)
            assert column["csv"] in words, (name, column)


def test_wiring_toml_holds_the_control_wire_size() -> None:
    assert _table("wiring") == {"control_size_mm2": 0.5}
