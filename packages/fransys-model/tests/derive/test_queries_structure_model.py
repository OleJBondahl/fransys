"""Tests: board netlists and aspect trees. Plus `schematic_functions`."""

import pytest
from connector_builders import make_connector
from plant import Plant

from fransys_model.derive import (
    board_netlist,
    connector_rows,
)
from fransys_model.vocab.enums import NetClass

# -- board_netlist's connected groups (decision model-0042) ------------------------------


# -- schematic_functions (model-0039) -----------------------------------------------


# -- schematic_functions and is_sole_unit_root (board-unit ruling, model-0041) --


# -- effective_placement (model-0040) ------------------------------


def test_board_netlist_names_an_undeclared_group_by_its_lowest_pin_in_natural_order() -> None:
    """`K1` has pins `10` and `2` in one group: the name takes `2`, not the plain-string `10`."""
    plant = Plant()
    board = plant.item("board", designation="A1")
    x1 = plant.item("x1", parent=board, designation="X1")
    k1 = plant.item("k1", parent=board, designation="K1")
    hub = plant.port(plant.function(x1, "x1"), "1")
    k1_fn = plant.function(k1, "coil")
    plant.wire(plant.port(k1_fn, "10"), hub, key="w10")
    plant.wire(plant.port(k1_fn, "2"), hub, key="w2")
    (net,) = board_netlist(plant.model(), board).nets
    assert net.name == "Net-(K1-2)"


@pytest.mark.rule("NET-NAMES-ALL-PRINTED")
def test_two_declared_nets_on_one_pin_both_name_the_conductor() -> None:
    """A netlist node is one net of all its pins, so it prints PE; a pin's table row takes no earth name from a bond (R7020)."""
    plant = Plant()
    board = plant.item("board", designation="A1")
    plant.item("j1", parent=board, designation="J1")
    _, pins = make_connector(plant, ("j1", "plug"), ("1", "2"))
    plant.net("z", (pins["1"],), name="ZETA")
    plant.net("a", (pins["1"],), name="ALPHA")
    plant.net("pe", (pins["2"],), name="PE", net_class=NetClass.PE)
    plant.wire(pins["1"], pins["2"], key="bond")
    model = plant.model()
    (row,) = connector_rows(model, board)
    (net,) = board_netlist(model, board).nets
    assert (row.pins[0].net, net.name) == ("ALPHA, ZETA", "ALPHA, PE, ZETA")
