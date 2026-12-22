"""Tests: board netlists and aspect trees. Plus `schematic_functions`."""

from plant import Plant

from fransys_model.derive import (
    board_netlist,
)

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
