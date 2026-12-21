"""`fr.derive` is the facade module of the ruled consumer list (API-DOCS A3, decision 0181).

The list below is the designer's P3 ruling, cut to the 39 names a consumer uses by R5987. A name added to or removed from `fr.derive.__all__`
needs a ruling and an edit here, and a guide entry.
"""

import fransys as fr

import fransys_model.derive as model_derive

RULED = frozenset(
    {
        "Aspect",
        "CELL_SEPARATOR",
        "ConnectorRow",
        "FunctionKind",
        "HarnessCable",
        "Operating",
        "PlcChannelRow",
        "TOP_LEVEL",
        "Unit",
        "aspect_nodes",
        "board_netlist",
        "boards",
        "bom_lines",
        "boundary",
        "cable_items",
        "cable_rows",
        "conductors",
        "connector_rows",
        "contents_rows",
        "designation_list",
        "effective_placement",
        "functions",
        "harness_wires",
        "item_designation",
        "item_location",
        "items",
        "net_of",
        "placements",
        "plc_channel_rows",
        "port_designation",
        "printed_designation",
        "revision_history",
        "supply_systems",
        "terminal_rows",
        "top_level_cables",
        "unconnected_ports",
        "unit_release",
        "units",
        "wire_rows",
    }
)


def test_the_facade_lists_exactly_the_ruled_names():
    assert set(fr.derive.__all__) == RULED


def test_every_ruled_name_is_the_model_derive_object():
    for name in RULED:
        assert getattr(fr.derive, name) is getattr(model_derive, name), name
