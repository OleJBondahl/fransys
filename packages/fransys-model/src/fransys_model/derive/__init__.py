"""Derived layer: indexes, closure, designations, passes, queries and rows (design/derive.md)."""

from fransys_model.derive.facts.children import unit_parent
from fransys_model.derive.facts.energy_flow import takes_energy
from fransys_model.derive.facts.figures import figure
from fransys_model.derive.facts.item_predicates import cable_items
from fransys_model.derive.facts.protection_symbols import protection_symbols
from fransys_model.derive.pole_lists import function_poles
from fransys_model.derive.texts.core_text import quantity_text
from fransys_model.layout import OverviewRef, OverviewRefKind
from fransys_model.refdef import Aspect
from fransys_model.vocab import (
    AspectNode,
    Boundary,
    Conductor,
    ConductorKind,
    Function,
    FunctionKind,
    Item,
    NetClass,
    Node,
    Operating,
    Placement,
    PowerKind,
    SupplySystem,
    Terminal,
    TerminalBoundary,
    Unit,
    UnitRelease,
)
from fransys_model.vocab.enums import ItemKind
from fransys_model.vocab.facets.wire import wire_facet_key
from fransys_model.vocab.facets.wire_row_hint import wire_row_hint_key
from fransys_model.vocab.parallel_loop import conductor_key, same_but_block, sorted_pair, spliced
from fransys_model.vocab.supply_system import rail_phase_problem
from fransys_model.vocab.tables import (
    aspect_nodes,
    boundaries,
    conductors,
    documents,
    function_templates,
    functions,
    internal_links,
    items,
    nodes,
    placements,
    port_templates,
    supply_systems,
    terminals,
    unit_releases,
    units,
)
from fransys_model.vocab.wiring_rows import rail_row

# Lazy: the checks import derive's submodules, so an eager import here would be a cycle.
lazy from fransys_model.checks import ALL_VALIDATORS

from .accessory_blocks import operated_by
from .bom import TopLevelScope
from .box_sides import pinned_box_sides
from .bridge_lanes import BRIDGE_PIECE_KEYS, BRIDGE_PIECES, bridge_lane_count, bridge_lanes, bridge_piece_key
from .bundles import bundle_of
from .carried_functions import accessory_functions, carried_functions
from .columns import (
    list_columns,
    list_csv_header,
    list_pdf_columns,
    list_pdf_heading,
)
from .connected_ports import boundary_rail_wires, connected_ports
from .contacts import LinkState, Throws, changeover_throws, link_state
from .core_list import core_list_rows, core_list_rows_of
from .core_pairs import cores_text
from .designation import (
    box_pin_text,
    end_outside_nested_unit,
    function_designation,
    is_own_unit_root,
    item_designation,
    location_node_designation,
    port_designation,
    port_marking,
    printed_designation,
    reference_designation,
    unit_location,
)
from .designation_connector import connector_label, connector_segments
from .designation_label import item_label, takes_parents_designation
from .document_pages import drawn_pages, ordered_pages
from .document_reading import document_reading
from .document_scope import document_bom_lines, document_designation_rows, document_plc_tables, document_scope, document_wire_rows
from .document_sets import named_across, printed_by_release, printing_document, set_context, set_unit, unit_has_printer
from .document_sheets import document_sheet_format, document_sheets_of
from .document_sizes import sizes_of
from .document_subject import scope_path, subject_label, unit_label
from .drawn_designations import drawn_designations
from .drawn_groups import function_group, function_moves
from .drawn_sheets import (
    cable_block_sizes,
    document_sheet,
    kind_sheet,
    mixed_sheet_groups,
    replica_only_sets,
    schematic_page_ids,
)
from .export_files import csv_dialect, export_bytes, export_path
from .export_names import document_export_name, export_name, export_prefix, export_set_name, name_key, reference_fragment
from .export_set import REPORT_KINDS, export_set
from .external import external
from .facade_reads import (
    document_ids,
    document_stems,
    has_documents,
    has_project,
    listing_interface,
    listing_revision_text,
    mpn_text,
    part_function_pins,
    part_records,
    subject_part_mpn,
    unit_chain_below,
    unit_ids,
    unit_key,
    unit_owned_ids,
)
from .facts.boundary_pins import unit_boundary_pins
from .facts.closure import LinkGroup, PhysicalNet, board_of_ports, item_of_port, link_groups, net_of, physical_nets, port_rails, required_groups
from .facts.conductor_facts import conductor_ends, is_bridge
from .facts.contacts import device_coil
from .facts.cores import cores_past_product
from .facts.drawn_closure import drawn_conductors_of, drawn_groups, drawn_net_of, drawn_physical_nets, drawn_pieces
from .facts.house_settings import export_form_of
from .facts.joins import port_joins
from .facts.junctions import junction_at
from .facts.keep_whole import keep_whole_sets
from .facts.mates import mate_pairs, touching_pairs
from .facts.part import conductor_of, contact_kind_of, implied_rest, is_contact_kind, pin_side, pole_pin_names, poles_of_template, template_throws
from .facts.plc_wiring import channel_takes
from .facts.rail_source import rail_source_unit
from .facts.roles import (
    changeover_functions,
    coil_ids,
    conductor_role,
    connector_ids,
    connector_pin_names,
    function_role,
    has_terminal_template,
    link_role,
)
from .facts.same_pin import same_pin_in
from .facts.strips import strip_of
from .facts.subjects import is_unit_owned_kind, record_key_text, subject_kind
from .facts.system_document import is_system_document
from .facts.unit_index import item_unit, unit_index, written_units
from .facts.unit_names import unit_design_of, unit_list_names, unit_name_unresolved, unit_placed_once, units_named
from .facts.unit_reach import live_boundary_functions, nested_boundary_functions, unused_functions, wired_inside_outside
from .facts.units import crosses_unit
from .far_pins import far_pins
from .finding_errors import error_count, errors_of, refuses
from .finding_marks import finding_marks
from .finding_where import finding_where
from .function_scopes import function_abroad, function_replicas, function_scopes, inner_wires, prints_where, scope_context
from .group_role import group_role
from .harness_blocks import cable_blocks, harness_cables_for, harness_runs, run_label, system_has_no_cable_or_harness, unshown_cables
from .ids import AspectNodeId, DocumentId, ItemId, PageId, UnitId, UnitReleaseId
from .indexes import build_indexes
from .instance_tag import label_refusal, unit_system_designation
from .item_boxes import box_port_text, item_box_views
from .kinds import cdp_kind, item_kind, only_connectors, signal_kind
from .layered import layered
from .library_grid import font_family, mm_per_division
from .list_cells import (
    CELL_SEPARATOR,
    cell_parts,
    cell_text,
    column_rows,
    column_values,
    pin_lines,
)
from .lookups import lowest_common_unit, terminal_items, unit_chain
from .loose import function_is_loose
from .marker_targets import target_lines, widest_target_line
from .marker_text import marker_line_targets, reference_targets
from .net_list import NetRow, net_list_rows
from .netlist_pins import board_pins, pin_text
from .numbering_moves import gone_or_moved
from .numbering_revision import new_in_revision_findings, revision_findings
from .numbering_seed import pin_positions, seed_pins
from .open_cores import open_core_rows
from .order import natural_key, plc_channel_tie
from .order_box_sides import side_order_key
from .order_groups import function_groups_in_order
from .order_hint_findings import check_order_hint_cycle, check_order_hint_draws_nothing
from .order_placements import function_placements, symbol_placements, where_targets
from .overview_field import field_devices, field_fold
from .overview_fold import fold_level
from .overview_lanes import (
    lane_head,
    overview_lane_nodes,
    overview_lane_strips,
    overview_power_lines,
    overview_strip_joins,
)
from .overview_levels import overview_level, strip_view
from .overview_location import box_place_chain, location_fold, location_place_title, location_texts
from .overview_marks import diff_marks, diff_rest
from .overview_stubs import overview_stub_west
from .overview_tabs import line_tabs
from .overview_text import overview_line_text
from .overview_tree import overview_tree, own_drawing_line
from .overview_view_rows import diagram_readings, overview_units, overview_view_rows
from .overview_views import signal_lens, unit_matrix
from .page_destination import ItemPage, cell_destination, item_pages
from .page_headings import continued_heading, page_headings
from .page_presets import document_page_kinds, has_form, page_preset
from .page_reference_text import covered_documents, page_document, page_reference_text, pdf_page, position_at, position_room, svg_keys
from .page_titles import page_title, page_title_forms, short_title
from .passes.numbering import Reserved, assign, numbering_findings
from .passes.parallel_loops import derive_parallel_loops
from .passes.plc_allocation import allocate_plc
from .passes.wire_rows import resolve_wire_rows
from .pin_views import connector_view, template_gender
from .placement_reads import (
    function_item,
    function_ports,
    has_function,
    item_functions,
    node_label,
    port_function,
    port_name,
)
from .plc_rack_cdp import cdp_module_name, rack_modules_for_cdp
from .plc_tables import plc_tables
from .plc_words import plc_list_rows, signal_word
from .pole_gangs import pole_gangs
from .potential import port_potential_current, port_potential_rank
from .power import is_earthed_or_hidden, is_pe_pin, is_rail_terminal, port_power_kind, power_kind
from .printed_power import port_power_text
from .printed_sets import document_drawing_sets, printed_drawing_sets
from .printed_tag import printed_strip_tag, printed_tag
from .queries import (
    TOP_LEVEL,
    board_netlist,
    boards,
    bom_lines,
    boundary,
    cable_list_rows,
    cable_list_rows_of,
    cable_rows,
    conductor_colour,
    connector_item,
    connector_items,
    connector_rows,
    connector_rows_of,
    contents_rows,
    current_revision,
    designation_list,
    document_unit,
    effective_placement,
    enclosing_boards,
    is_black_box_item,
    item_description,
    list_context,
    overview_graph,
    pdf_texts,
    plc_channel_rows,
    plc_rack_modules,
    revision_history,
    revision_text,
    schematic_functions,
    standalone,
    terminal_rows,
    terminal_strips,
    top_level_cables,
    unconnected_ports,
    unit_connector_items,
    unit_items,
    unit_release,
    wire_rows,
)
from .release_identity import release_identity
from .release_previous import (
    pin_source,
    pin_source_pins,
    previous_release,
    previous_release_listing,
)
from .release_rows import manifest_rows, nested_units, rebaseline_subjects
from .required_drawn import required_drawn
from .ring_out import ring_out_cells, ring_out_headers, ring_out_rows, ring_out_statuses, ring_out_title, ring_out_words
from .rows import (
    BoardNetlist,
    BomLine,
    CableListRow,
    CableRow,
    ConnectorPin,
    ConnectorRow,
    ContentsRow,
    DesignationRow,
    HarnessCable,
    HarnessCore,
    HarnessEnd,
    HarnessPin,
    LineRef,
    MatrixCell,
    NetlistNode,
    NetlistPart,
    OverviewBox,
    OverviewLine,
    OverviewLinkKind,
    OverviewNode,
    TerminalRow,
    UnitMatrix,
    WireRow,
)
from .rows_bridge_lanes import BridgeLane, BridgeLanes, BridgePieceRow
from .rows_cable_run import CableBlockRef
from .rows_cores import CoreListRow, OpenCoreRow
from .rows_document_row import (
    DocumentRow,
    RevisionRow,
    document_row,
    document_rows,
    revision_rows,
)
from .rows_drawn import Carried, CarriedReason, ConductorEnd, FunctionSymbol
from .rows_drawn_sheets import CableBlockSize, ReplicaOnlySet, SheetGroup, SheetRow
from .rows_export_set import ExportRow
from .rows_item_boxes import BoxCandidate, BoxPort, ItemBoxView
from .rows_marks import DiffMark, DiffRest, DiffViewMarks, FindingHold, FindingMark
from .rows_netlist import BoardPins, NetlistPin, PinNet
from .rows_numbering import AssignedSeed, PinPosition, SeedRows, UnitTagSeed
from .rows_overview import FoldLevel, LocationFold, StubPlace, TreeRow
from .rows_overview_view import ViewBox, ViewLine, ViewMember, ViewRows
from .rows_page import ListKey, PageForm, PagePreset
from .rows_page_index import PageIndexRow, page_index_rows
from .rows_plc import (
    CdpChannel,
    CdpRackModule,
    ChannelScaling,
    LensChannel,
    LensModule,
    PlcChannelRow,
    PlcRackChannel,
    PlcRackModule,
    PlcTable,
    SignalKind,
)
from .rows_pole_gangs import PoleGang
from .rows_poles import Pole
from .rows_readability import (
    DrawnPageReading,
    DrawnReading,
)
from .rows_ring_out import RingOutKind, RingOutRow, RingOutWords
from .rows_series_parallel import SeriesParallel, SeriesRow, SeriesRowPart
from .rows_sheet import DiagramSheet, SheetKey, Sizes, TitleBlockFields, TitleBlockStrings, sheet_key_text
from .rows_sheet_pages import (
    DocumentSheets,
    FieldForms,
    FrameStrip,
    SheetBackground,
    SheetFrame,
    SheetPage,
    TitleBlockOverflow,
)
from .series_parallel import series_parallel
from .sheets import diagram_sheets
from .sideless_pins import SidelessPins, sideless_pins
from .stands import hangs_on, hidden_pins, power_ends_split, power_identity, rail_drawn_by, stands, stands_among
from .stub_far import conductor_cables, stub_far
from .stub_text import stub_texts, where_line
from .symbol_port_subject import symbol_port_subject
from .tag_text import item_tag_text, run_point_text, strip_tag_text, tag_text
from .title_block import document_facts, project_facts
from .title_block_words import title_block_forms
from .unit_nodes import own_nodes
from .unit_racks import unit_racks
from .unprinted_set_findings import check_unprinted_sets
from .unused import function_is_idle_terminal, function_is_reached, function_is_unused, port_is_unused
from .view_rollup import place_members
from .wire_marking import wire_marking
from .wiring_ends import strip_side_headings

__all__ = [
    "ALL_VALIDATORS",
    "BRIDGE_PIECES",
    "BRIDGE_PIECE_KEYS",
    "CELL_SEPARATOR",
    "REPORT_KINDS",
    "TOP_LEVEL",
    "Aspect",
    "AspectNode",
    "AspectNodeId",
    "AssignedSeed",
    "BoardNetlist",
    "BoardPins",
    "BomLine",
    "Boundary",
    "BoxCandidate",
    "BoxPort",
    "BridgeLane",
    "BridgeLanes",
    "BridgePieceRow",
    "CableBlockRef",
    "CableBlockSize",
    "CableListRow",
    "CableRow",
    "Carried",
    "CarriedReason",
    "CdpChannel",
    "CdpRackModule",
    "ChannelScaling",
    "Conductor",
    "ConductorEnd",
    "ConductorKind",
    "ConnectorPin",
    "ConnectorRow",
    "ContentsRow",
    "CoreListRow",
    "DesignationRow",
    "DiagramSheet",
    "DiffMark",
    "DiffRest",
    "DiffViewMarks",
    "DocumentId",
    "DocumentRow",
    "DocumentSheets",
    "DrawnPageReading",
    "DrawnReading",
    "ExportRow",
    "FieldForms",
    "FindingHold",
    "FindingMark",
    "FoldLevel",
    "FrameStrip",
    "Function",
    "FunctionKind",
    "FunctionSymbol",
    "HarnessCable",
    "HarnessCore",
    "HarnessEnd",
    "HarnessPin",
    "Item",
    "ItemBoxView",
    "ItemId",
    "ItemKind",
    "ItemPage",
    "LensChannel",
    "LensModule",
    "LineRef",
    "LinkGroup",
    "LinkState",
    "ListKey",
    "LocationFold",
    "MatrixCell",
    "NetClass",
    "NetRow",
    "NetlistNode",
    "NetlistPart",
    "NetlistPin",
    "Node",
    "OpenCoreRow",
    "Operating",
    "OverviewBox",
    "OverviewLine",
    "OverviewLinkKind",
    "OverviewNode",
    "OverviewRef",
    "OverviewRefKind",
    "PageForm",
    "PageId",
    "PageIndexRow",
    "PagePreset",
    "PhysicalNet",
    "PinNet",
    "PinPosition",
    "Placement",
    "PlcChannelRow",
    "PlcRackChannel",
    "PlcRackModule",
    "PlcTable",
    "Pole",
    "PoleGang",
    "PowerKind",
    "ReplicaOnlySet",
    "Reserved",
    "RevisionRow",
    "RingOutKind",
    "RingOutRow",
    "RingOutWords",
    "SeedRows",
    "SeriesParallel",
    "SeriesRow",
    "SeriesRowPart",
    "SheetBackground",
    "SheetFrame",
    "SheetGroup",
    "SheetKey",
    "SheetPage",
    "SheetRow",
    "SidelessPins",
    "SignalKind",
    "Sizes",
    "StubPlace",
    "SupplySystem",
    "Terminal",
    "TerminalBoundary",
    "TerminalRow",
    "Throws",
    "TitleBlockFields",
    "TitleBlockOverflow",
    "TitleBlockStrings",
    "TopLevelScope",
    "TreeRow",
    "Unit",
    "UnitId",
    "UnitMatrix",
    "UnitRelease",
    "UnitReleaseId",
    "UnitTagSeed",
    "ViewBox",
    "ViewLine",
    "ViewMember",
    "ViewRows",
    "WireRow",
    "accessory_functions",
    "allocate_plc",
    "aspect_nodes",
    "assign",
    "board_netlist",
    "board_of_ports",
    "board_pins",
    "boards",
    "bom_lines",
    "boundaries",
    "boundary",
    "boundary_rail_wires",
    "box_pin_text",
    "box_place_chain",
    "box_port_text",
    "bridge_lane_count",
    "bridge_lanes",
    "bridge_piece_key",
    "build_indexes",
    "bundle_of",
    "cable_block_sizes",
    "cable_blocks",
    "cable_items",
    "cable_list_rows",
    "cable_list_rows_of",
    "cable_rows",
    "carried_functions",
    "cdp_kind",
    "cdp_module_name",
    "cell_destination",
    "cell_parts",
    "cell_text",
    "changeover_functions",
    "changeover_throws",
    "channel_takes",
    "check_order_hint_cycle",
    "check_order_hint_draws_nothing",
    "check_unprinted_sets",
    "coil_ids",
    "column_rows",
    "column_values",
    "conductor_cables",
    "conductor_colour",
    "conductor_ends",
    "conductor_key",
    "conductor_of",
    "conductor_role",
    "conductors",
    "connected_ports",
    "connector_ids",
    "connector_item",
    "connector_items",
    "connector_label",
    "connector_pin_names",
    "connector_rows",
    "connector_rows_of",
    "connector_segments",
    "connector_view",
    "contact_kind_of",
    "contents_rows",
    "continued_heading",
    "core_list_rows",
    "core_list_rows_of",
    "cores_past_product",
    "cores_text",
    "covered_documents",
    "crosses_unit",
    "csv_dialect",
    "current_revision",
    "derive_parallel_loops",
    "designation_list",
    "device_coil",
    "diagram_readings",
    "diagram_sheets",
    "diff_marks",
    "diff_rest",
    "document_bom_lines",
    "document_designation_rows",
    "document_drawing_sets",
    "document_export_name",
    "document_facts",
    "document_ids",
    "document_page_kinds",
    "document_plc_tables",
    "document_reading",
    "document_row",
    "document_rows",
    "document_scope",
    "document_sheet",
    "document_sheet_format",
    "document_sheets_of",
    "document_stems",
    "document_unit",
    "document_wire_rows",
    "documents",
    "drawn_conductors_of",
    "drawn_designations",
    "drawn_groups",
    "drawn_net_of",
    "drawn_pages",
    "drawn_physical_nets",
    "drawn_pieces",
    "effective_placement",
    "enclosing_boards",
    "end_outside_nested_unit",
    "error_count",
    "errors_of",
    "export_bytes",
    "export_form_of",
    "export_name",
    "export_path",
    "export_prefix",
    "export_set",
    "export_set_name",
    "external",
    "far_pins",
    "field_devices",
    "field_fold",
    "figure",
    "finding_marks",
    "finding_where",
    "fold_level",
    "font_family",
    "function_abroad",
    "function_designation",
    "function_group",
    "function_groups_in_order",
    "function_is_idle_terminal",
    "function_is_loose",
    "function_is_reached",
    "function_is_unused",
    "function_item",
    "function_moves",
    "function_placements",
    "function_poles",
    "function_ports",
    "function_replicas",
    "function_role",
    "function_scopes",
    "function_templates",
    "functions",
    "gone_or_moved",
    "group_role",
    "hangs_on",
    "harness_cables_for",
    "harness_runs",
    "has_documents",
    "has_form",
    "has_function",
    "has_project",
    "has_terminal_template",
    "hidden_pins",
    "implied_rest",
    "inner_wires",
    "internal_links",
    "is_black_box_item",
    "is_bridge",
    "is_contact_kind",
    "is_earthed_or_hidden",
    "is_own_unit_root",
    "is_pe_pin",
    "is_rail_terminal",
    "is_system_document",
    "is_unit_owned_kind",
    "item_box_views",
    "item_description",
    "item_designation",
    "item_functions",
    "item_kind",
    "item_label",
    "item_of_port",
    "item_pages",
    "item_tag_text",
    "item_unit",
    "items",
    "junction_at",
    "keep_whole_sets",
    "kind_sheet",
    "label_refusal",
    "lane_head",
    "layered",
    "line_tabs",
    "link_groups",
    "link_role",
    "link_state",
    "list_columns",
    "list_context",
    "list_csv_header",
    "list_pdf_columns",
    "list_pdf_heading",
    "listing_interface",
    "listing_revision_text",
    "live_boundary_functions",
    "location_fold",
    "location_node_designation",
    "location_place_title",
    "location_texts",
    "lowest_common_unit",
    "manifest_rows",
    "marker_line_targets",
    "mate_pairs",
    "mixed_sheet_groups",
    "mm_per_division",
    "mpn_text",
    "name_key",
    "named_across",
    "natural_key",
    "nested_boundary_functions",
    "nested_units",
    "net_list_rows",
    "net_of",
    "new_in_revision_findings",
    "node_label",
    "nodes",
    "numbering_findings",
    "only_connectors",
    "open_core_rows",
    "operated_by",
    "ordered_pages",
    "overview_graph",
    "overview_lane_nodes",
    "overview_lane_strips",
    "overview_level",
    "overview_line_text",
    "overview_power_lines",
    "overview_strip_joins",
    "overview_stub_west",
    "overview_tree",
    "overview_units",
    "overview_view_rows",
    "own_drawing_line",
    "own_nodes",
    "page_document",
    "page_headings",
    "page_index_rows",
    "page_preset",
    "page_reference_text",
    "page_title",
    "page_title_forms",
    "part_function_pins",
    "part_records",
    "pdf_page",
    "pdf_texts",
    "physical_nets",
    "pin_lines",
    "pin_positions",
    "pin_side",
    "pin_source",
    "pin_source_pins",
    "pin_text",
    "pinned_box_sides",
    "place_members",
    "placements",
    "plc_channel_rows",
    "plc_channel_tie",
    "plc_list_rows",
    "plc_rack_modules",
    "plc_tables",
    "pole_gangs",
    "pole_pin_names",
    "poles_of_template",
    "port_designation",
    "port_function",
    "port_is_unused",
    "port_joins",
    "port_marking",
    "port_name",
    "port_potential_current",
    "port_potential_rank",
    "port_power_kind",
    "port_power_text",
    "port_rails",
    "port_templates",
    "position_at",
    "position_room",
    "power_ends_split",
    "power_identity",
    "power_kind",
    "previous_release",
    "previous_release_listing",
    "printed_by_release",
    "printed_designation",
    "printed_drawing_sets",
    "printed_strip_tag",
    "printed_tag",
    "printing_document",
    "prints_where",
    "project_facts",
    "protection_symbols",
    "quantity_text",
    "rack_modules_for_cdp",
    "rail_drawn_by",
    "rail_phase_problem",
    "rail_row",
    "rail_source_unit",
    "rebaseline_subjects",
    "record_key_text",
    "reference_designation",
    "reference_fragment",
    "reference_targets",
    "refuses",
    "release_identity",
    "replica_only_sets",
    "required_drawn",
    "required_groups",
    "resolve_wire_rows",
    "revision_findings",
    "revision_history",
    "revision_rows",
    "revision_text",
    "ring_out_cells",
    "ring_out_headers",
    "ring_out_rows",
    "ring_out_statuses",
    "ring_out_title",
    "ring_out_words",
    "run_label",
    "run_point_text",
    "same_but_block",
    "same_pin_in",
    "schematic_functions",
    "schematic_page_ids",
    "scope_context",
    "scope_path",
    "seed_pins",
    "series_parallel",
    "set_context",
    "set_unit",
    "sheet_key_text",
    "short_title",
    "side_order_key",
    "sideless_pins",
    "signal_kind",
    "signal_lens",
    "signal_word",
    "sizes_of",
    "sorted_pair",
    "spliced",
    "standalone",
    "stands",
    "stands_among",
    "strip_of",
    "strip_side_headings",
    "strip_tag_text",
    "strip_view",
    "stub_far",
    "stub_texts",
    "subject_kind",
    "subject_label",
    "subject_part_mpn",
    "supply_systems",
    "svg_keys",
    "symbol_placements",
    "symbol_port_subject",
    "system_has_no_cable_or_harness",
    "tag_text",
    "takes_energy",
    "takes_parents_designation",
    "target_lines",
    "template_gender",
    "template_throws",
    "terminal_items",
    "terminal_rows",
    "terminal_strips",
    "terminals",
    "title_block_forms",
    "top_level_cables",
    "touching_pairs",
    "unconnected_ports",
    "unit_boundary_pins",
    "unit_chain",
    "unit_chain_below",
    "unit_connector_items",
    "unit_design_of",
    "unit_has_printer",
    "unit_ids",
    "unit_index",
    "unit_items",
    "unit_key",
    "unit_label",
    "unit_list_names",
    "unit_location",
    "unit_matrix",
    "unit_name_unresolved",
    "unit_owned_ids",
    "unit_parent",
    "unit_placed_once",
    "unit_racks",
    "unit_release",
    "unit_releases",
    "unit_system_designation",
    "units",
    "units_named",
    "unshown_cables",
    "unused_functions",
    "where_line",
    "where_targets",
    "widest_target_line",
    "wire_facet_key",
    "wire_marking",
    "wire_row_hint_key",
    "wire_rows",
    "wired_inside_outside",
    "written_units",
]
