"""layout-0395 3b-4, R535 R-A: an obstacle is a keep; its hard cells hold the owner's symbol.

A wire of a symbol that owns the box may start or end in it; every other wire is kept out.
"""

from __future__ import annotations

from dataclasses import replace
from itertools import product
from pathlib import Path

from fransys_layout.core import Box
from fransys_layout.core import occupancy as occupancy_module
from fransys_layout.core.clearance import Keep, KeepKind
from fransys_layout.core.occupancy import Occupancy
from fransys_layout.core.route import _mark_fixed
from fransys_layout.core.route_astar import Leg, astar

from .route_fixtures import link_env

STEP = 8
ENV = link_env({"a": (8, 8, "E"), "b": (160, 8, "W")}, {})
MARKER = Keep("", Box(64, 24, 16, 16), KeepKind.MARKER, "a", "x", (64, 32))  # cells x 8..10, y 3..5
OTHER = Keep("", Box(80, 24, 16, 16), KeepKind.MARKER, "b", "y", (80, 32))  # cells x 10..12, y 3..5
PORT = (8, 4)  # the marker's port cell, on the box's west edge


def _grid(*keeps: Keep) -> Occupancy:
    grid = Occupancy(24, 12, STEP)
    _mark_fixed(replace(ENV, placed={}, obstacles=keeps), grid)
    return grid


def _reach(net: str, own: frozenset[str]):
    return astar(_grid(MARKER), Leg(net, (0, 4), PORT, own=own, free=frozenset({PORT}) if "a" in own else frozenset()), ENV.options)


def test_a_wire_ends_at_its_own_markers_port_cell_on_the_box_edge() -> None:
    path = _reach("x", frozenset({"a"}))
    assert path is not None
    assert path[-1] == PORT


def test_a_wire_of_another_net_is_blocked_from_that_cell() -> None:
    assert _reach("y", frozenset({"b"})) is None
    assert _reach("y", frozenset()) is None


def test_the_box_is_closed_on_its_far_edge_and_owners_union_over_one_port_cell() -> None:
    anchors = (MARKER._replace(port=OTHER.port), OTHER)  # both ports on cell (10, 4); a marker's port is open only to its own end (R6590)
    grid = _grid(*(k._replace(kind=KeepKind.ANCHOR) for k in anchors))
    assert grid.hard[10, 4] == frozenset()
    assert grid.admitted == {(10, 4): {("a", "x"), ("b", "y")}}
    assert grid.hard[10, 5] == frozenset()  # the shared column away from the port cell
    assert grid.hard[8, 3] == frozenset()
    assert grid.hard[12, 5] == frozenset()  # the far edge is hard


def _beside(dx: int, dy: int) -> tuple[Occupancy, Box, list[tuple[tuple[int, int], tuple[int, int]]]]:
    """A page with one 60 x 60 box, and the ends of a wire on each side's nearest free line (top, bottom, left, right)."""
    box = Box(80 + dx, 80 + dy, 60, 60)
    grid = Occupancy(32, 32, STEP)
    _mark_fixed(replace(ENV, placed={}, obstacles=(MARKER._replace(box=box, port=None),)), grid)
    sides = [((8, j), (21, j)) for j in (box.y // STEP - 1, (box.y + box.h) // STEP + 1)]
    return grid, box, sides + [((i, 8), (i, 21)) for i in (box.x // STEP - 1, (box.x + box.w) // STEP + 1)]


def test_a_wire_with_a_free_second_path_keeps_a_grid_from_all_four_sides_at_every_offset() -> None:
    for dx, dy in product(range(STEP), repeat=2):  # R7316: a far edge off the grid once left 1 to 7
        grid, box, sides = _beside(dx, dy)
        for start, goal in sides:
            path = astar(grid, Leg("x", start, goal), ENV.options)
            at = [(i * STEP, j * STEP) for i, j in path or ()]
            assert min(max(box.x - x, x - box.x - box.w, box.y - y, y - box.y - box.h) for x, y in at) >= STEP, at


def test_a_wire_with_no_second_path_is_still_drawn_on_the_dear_line() -> None:
    grid, _, sides = _beside(1, 1)
    start, goal = sides[1]  # under the box, 7 units off it
    grid.mark_box(Box(0, 0, 256, start[1] * STEP))
    grid.mark_box(Box(0, (start[1] + 1) * STEP, 256, 64))
    assert {j for _, j in astar(grid, Leg("x", start, goal), ENV.options) or ()} == {start[1]}


def test_occupancy_imports_no_marker_name() -> None:
    source = Path(occupancy_module.__file__).read_text()
    assert "marker" not in source.lower()
    assert "Keep" not in source
