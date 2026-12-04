"""Tests: terminals, conductors and ports (decision 0021)."""

from plant import Plant
from query_builders import make_pin, make_terminal

from fransys_model.derive import terminal_rows


def test_many_conductors_on_one_terminal_come_out_with_their_far_ends() -> None:
    """Eight conductors per role: too many for a set's iteration order to look sorted."""
    plant = Plant()
    strip = plant.item("x1", designation="X1")
    terminal = make_terminal(plant, "x1", "t1", group="L", index=1)
    inside = [plant.wire(make_pin(plant, f"in-{n}", f"K{n}"), terminal.internal, key=f"in-{n}") for n in range(8)]
    outside = [plant.wire(make_pin(plant, f"out-{n}", f"B{n}"), terminal.external, key=f"out-{n}") for n in range(8)]
    (row,) = terminal_rows(plant.model(), strip)
    assert set(row.internal) == set(inside)
    assert set(row.external) == set(outside)
    assert row.internal_ends == tuple(f"-K{n}:1" for n in range(8))  # `terminal_rows` follows the far end
    assert row.external_ends == tuple(f"-B{n}:1" for n in range(8))
