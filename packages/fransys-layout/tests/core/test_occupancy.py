"""ROUTE-FIX E: the occupancy grid is the page's one obstacle index; counts read its marks."""

import pytest

from fransys_layout.core import Box
from fransys_layout.core.clearance import KeepKind, room
from fransys_layout.core.occupancy import Occupancy, cells_between
from fransys_layout.core.outputs import Gap

STEP = 8


def at(grid: Occupancy, cell: tuple[int, int]) -> int:
    i = grid.index(cell)
    assert i is not None
    return i


def marked(grid: Occupancy, cell: tuple[int, int]) -> dict[str, tuple[int, int, int]]:
    """What the search reads in the cell: per net, its wires along h and v and its ends."""
    names = {i: net for net, i in grid.ids.items()}
    return {names[o]: (h, v, e) for o, h, v, e in grid.marks[at(grid, cell)] or ()}


def walls(grid: Occupancy, cell: tuple[int, int]) -> frozenset[str] | None:
    """The owners of the hard box the search reads in the cell, None where there is none."""
    return grid.walls[at(grid, cell)]


@pytest.fixture
def grid() -> Occupancy:
    return Occupancy(12, 8, STEP)


@pytest.fixture
def crossed(grid: Occupancy) -> Occupancy:
    grid.mark_wire("x", ((16, 8), (16, 40)))
    return grid


def test_a_box_is_hard_for_every_net_and_axis(grid: Occupancy) -> None:
    grid.mark_box(Box(16, 8, 16, 8))
    assert walls(grid, (2, 1)) == walls(grid, (3, 1)) == frozenset()
    assert walls(grid, (4, 1)) is None


def test_a_wire_is_marked_on_its_own_axis_and_crossed_on_the_other(crossed: Occupancy) -> None:
    assert marked(crossed, (2, 2)) == {"x": (0, 1, 0)}
    assert crossed.crossing((2, 2), "h", "n") == 1
    assert crossed.crossing((2, 2), "v", "n") == 0
    assert crossed.crossing((2, 2), "h", "x") == 0


def test_removing_a_net_clears_its_cells_and_its_runs(grid: Occupancy) -> None:
    grid.mark_wire("x", ((0, 8), (40, 8)))
    grid.mark_wire("y", ((8, 8), (32, 8)))
    assert grid.collinear() == 1
    grid.remove_net("y")
    assert grid.collinear() == 0


def test_collinear_counts_two_nets_overlapping_on_one_line_not_touching_ends(grid: Occupancy) -> None:
    grid.mark_wire("a", ((0, 8), (40, 8)))
    grid.mark_wire("b", ((40, 8), (72, 8)))
    assert grid.collinear() == 0
    grid.mark_wire("c", ((32, 8), (56, 8)))
    assert grid.collinear() == 2
    same = Occupancy(12, 8, STEP)  # two runs of one net are not collinear overlaps
    same.mark_wire("a", ((0, 8), (40, 8)))
    same.mark_wire("a", ((16, 8), (56, 8)))
    assert same.collinear() == 0


def test_columns_used_counts_nets_strictly_inside_the_gap_and_its_band(grid: Occupancy) -> None:
    for net, x in (("a", 40), ("b", 40), ("c", 48), ("d", 36), ("e", 64)):
        grid.mark_wire(net, ((x, 0), (x, 24)))
    assert grid.columns_used(Gap("g", 1, "L", "R", 36, 64, 1)) == 3
    assert grid.columns_used(Gap("g", 1, "L", "R", 36, 64, 1, 100, 200)) == 0
    assert grid.columns_used(Gap("g", 1, "L", "R", 36, 64, 1, 10, 200)) == 3


def test_cells_between_covers_both_ends_of_a_run() -> None:
    assert cells_between((8, 16), (32, 16), STEP) == [(1, 2), (2, 2), (3, 2), (4, 2)]


def test_a_wire_end_on_another_nets_run_is_a_touch_in_both_directions(grid: Occupancy) -> None:
    """R439: a trunk ending on a foreign drop, and the drop passing a trunk end, both touch."""
    drop, trunk = ((24, 8), (24, 80)), ((24, 40), (64, 40))
    grid.mark_wire("drop", drop)
    assert bool(grid.conflicts("trunk", trunk))
    grid = Occupancy(12, 8, STEP)
    grid.mark_wire("trunk", trunk)
    assert bool(grid.conflicts("drop", drop))


def test_a_port_end_blocks_every_other_net_and_none_of_its_own(grid: Occupancy) -> None:
    """R472: a pin's end is foreign to a wire of another net, whether or not it has a wire."""
    grid.mark_end("x", (16, 16))
    assert grid.touched((2, 2), "n")
    assert marked(grid, (2, 2)) == {"x": (0, 0, 1)}
    assert not grid.touched((2, 2), "x")
    assert bool(grid.conflicts("n", ((0, 16), (40, 16))))
    assert not grid.conflicts("x", ((0, 16), (40, 16)))


def test_unmarking_a_wire_leaves_the_nets_other_wire_and_the_pin_ends(grid: Occupancy) -> None:
    grid.mark_end("x", (0, 40))
    grid.mark_wire("x", ((0, 8), (40, 8), (40, 24)))
    grid.mark_wire("x", ((0, 56), (24, 56)))
    grid.unmark_wire("x", ((0, 8), (40, 8), (40, 24)))
    keep = Occupancy(12, 8, STEP)
    keep.mark_end("x", (0, 40))
    keep.mark_wire("x", ((0, 56), (24, 56)))
    assert grid.used == keep.used
    assert grid.ends == keep.ends
    assert {k: v for k, v in grid.runs.items() if v} == {k: v for k, v in keep.runs.items() if v}


def test_a_box_is_closed_on_its_far_edge_as_clearance_counts_it(grid: Occupancy) -> None:
    """R535 R-C: a wire along the far edge is blocked, one cell outside is free; one predicate."""
    from fransys_layout.core.clearance import Keep

    box = Box(16, 8, 16, 8)  # edges on grid lines: x 16..32, y 8..16
    grid.mark_box(box, edge="closed")
    assert walls(grid, (4, 1)) is not None, "far edge column"
    assert walls(grid, (2, 2)) is not None, "far edge row"
    assert walls(grid, (2, 1)) is not None, "near edge"
    assert walls(grid, (5, 1)) is None, "one cell outside"
    assert walls(grid, (2, 3)) is None, "one cell outside"
    keep = [Keep("", box, KeepKind.FOOTPRINT, "o")]
    for i in range(12):
        for j in range(8):
            point = Box(i * STEP, j * STEP, 0, 0)
            if room(point, keep):
                assert (i, j) in grid.hard, (i, j)


def test_unmarking_a_wire_keeps_another_wires_mark_on_a_shared_cell(grid: Occupancy) -> None:
    """A cell shared with another net, and one doubled by the same net, loses one mark only."""
    grid.mark_wire("x", ((0, 8), (40, 8)))
    grid.mark_wire("y", ((16, 0), (16, 24)))
    grid.mark_wire("x", ((8, 8), (24, 8)))
    grid.unmark_wire("x", ((0, 8), (40, 8)))
    assert grid.used[(2, 1)] == [("y", "v"), ("x", "h")]
    assert grid.used[(1, 1)] == [("x", "h")]
    assert (0, 1) not in grid.used


def test_a_hard_cell_is_open_to_a_wire_of_its_owner_only(grid: Occupancy) -> None:
    grid.mark_box(Box(16, 8, 16, 8), frozenset({"S"}), edge="closed")
    assert walls(grid, (2, 1)) == walls(grid, (4, 2)) == {"S"}, "far edges included"
    grid.admit((2, 1), "T", "n")
    assert grid.passable("f:n", frozenset({"T"})) == {at(grid, (2, 1))}
    assert not grid.passable("m", frozenset({"T"}))
    assert not grid.passable("n", frozenset())


def test_the_flat_marks_follow_every_write_as_a_rebuild_would(grid: Occupancy) -> None:
    grid.mark_wire("x", ((16, 8), (16, 40)))
    grid.mark_wire("y", ((0, 24), (40, 24)))
    grid.mark_end("port", (16, 24))
    grid.mark_wire("x", ((0, 40), (24, 40)))
    grid.unmark_wire("x", ((16, 8), (16, 40)))
    assert marked(grid, (2, 3)) == {"y": (1, 0, 0), "port": (0, 0, 1)}
    grid.remove_net("y")
    assert marked(grid, (2, 3)) == {"port": (0, 0, 1)}
    assert marked(grid, (1, 5)) == {"x": (1, 0, 0)}
    assert not marked(grid, (2, 1))


def test_a_write_off_the_grid_reaches_no_flat_cell() -> None:
    grid = Occupancy(8, 9, STEP)
    grid.mark_wire("x", ((24, 88), (40, 88)))  # cells (3..5, 11): x*rows+y would alias (4, 2) and its neighbours
    grid.mark_end("x", (-8, 0))
    grid.mark_box(Box(24, 88, 8, 8))
    grid.add_history((3, 11), "h", 5)
    assert grid.used[3, 11] == [("x", "h")]
    assert grid.marks == [None] * 72
    assert grid.walls == [None] * 72
    assert not any(grid.toll)


def test_history_accumulates_and_outlives_remove_net(crossed: Occupancy) -> None:
    crossed.add_history((2, 2), "v", 3)
    crossed.add_history((2, 2), "v", 4)
    crossed.remove_net("x")
    assert crossed.history == {((2, 2), "v"): 7}
    assert crossed.toll[at(crossed, (2, 2)) * 3 + 2] == 7
    assert not marked(crossed, (2, 2))


def test_conflicts_list_a_corner_on_another_nets_wire_and_a_run_along_it(grid: Occupancy) -> None:
    grid.mark_wire("x", ((16, 8), (16, 40)))
    assert grid.conflicts("n", ((0, 24), (16, 24), (16, 56))) == [
        ((2, 3), "h"),
        ((2, 3), "v"),
        ((2, 3), "v"),
        ((2, 4), "v"),
        ((2, 5), "v"),
    ]
    assert not grid.conflicts("n", ((0, 24), (40, 24)))


def test_unmarking_a_wire_its_net_lost_to_remove_net_is_a_no_op(grid: Occupancy) -> None:
    """A net with a rise and a link: the link's lift took the rise's marks, and the rise's lift reverses nothing."""
    grid.mark_wire("x", ((0, 8), (40, 8), (40, 24)))
    grid.remove_net("x")
    grid.unmark_wire("x", ((0, 8), (40, 8), (40, 24)))
    assert not grid.used
    assert not grid.ends
    assert not any(grid.marks)


def test_own_is_the_net_whose_wire_is_in_the_cell_and_foreign_the_others(crossed: Occupancy) -> None:
    assert crossed.own((2, 2), "x")
    assert not crossed.own((2, 2), "y")
    assert not crossed.own((5, 5), "x")
    assert crossed.foreign((2, 2), "y")


def test_labelled_holds_a_texts_interior_cells_only(grid: Occupancy) -> None:
    """R4169.1, layout-0654: the far edge is hard for every wire but is no label cell, so an anchor run along it stays no label hit."""
    grid.mark_text(Box(16, 8, 16, 8))
    assert (4, 1) in grid.hard
    assert grid.labelled == {(2, 1), (3, 1)}
