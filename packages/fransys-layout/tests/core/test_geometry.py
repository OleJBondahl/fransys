"""Tests for core/geometry.py: rotation, footprints, anchors and lane stacking."""

from dataclasses import replace

from options_fixtures import core_options
from turn_fixtures import views_of

from fransys_layout.core import overlaps
from fransys_layout.core.flow_values import Cell, Lane
from fransys_layout.core.geometry import (
    cell_anchor,
    cell_footprint,
    column_extent,
    lane_extent,
    marker_reach,
    pin_xy,
    stack_lane,
    stair_room,
)
from fransys_layout.core.sym_values import Sym
from fransys_layout.core.values import Box, Orientation, Pin, Size

R0_TO_R270 = ("R0", "R90", "R180", "R270")


FOOTPRINT = Box(-8, -16, 16, 32)


def make_sym(
    sym_id: str = "U1",
    *,
    footprint: Box = FOOTPRINT,
    row_footprint: Box | None = None,
    pins: tuple[Pin, ...] = (),
) -> Sym:
    """A symbol with the given footprint and pins; the other fields are inert."""
    body = Box(-8, -8, 16, 16)
    keepout = Box(-8, -16, 16, 32)
    return Sym(
        id=sym_id,
        group=None,
        unit="u",
        labels={"": Size(0, 0)},
        pins=pins,
        nodes=(),
        views=views_of(body, keepout, footprint, pins, R0_TO_R270, row_footprint=row_footprint),
        rank=0,
    )


def make_cell(
    sym_id: str = "U1",
    orient: Orientation = "R0",
    top: str | None = None,
    bottom: str | None = None,
) -> Cell:
    """A cell of sym_id at orient with the given lane pins."""
    return Cell(sym=sym_id, orient=orient, top_pin=top, bottom_pin=bottom)


def test_stack_lane_puts_cells_a_wire_min_apart() -> None:
    """Two 32 G footprints with wire_min 8 stack 40 apart, leaving an 8 G gap."""
    syms = {"U1": make_sym()}
    cells = (make_cell(), make_cell())
    ys, height = stack_lane(
        syms,
        cells,
        core_options(
            wire_min=8,
        ),
    )
    assert ys == (16, 56)
    assert ys[1] - ys[0] == 40
    assert height == 72


def test_column_extent_spans_both_lanes() -> None:
    """Lanes at offsets 0 and 24 reach from -8 to 32 against lane 0's wire."""
    syms = {"U1": make_sym()}
    lanes = (Lane(cells=(make_cell(),), offset=0), Lane(cells=(make_cell(),), offset=24))
    assert column_extent(syms, lanes) == (-8, 32)


def test_lane_extent_uses_the_footprint_not_the_body() -> None:
    """The lane reach is the full footprint against the lane pin."""
    syms = {"U1": make_sym()}
    assert lane_extent(syms, (make_cell(),)) == (-8, 8)


def test_pin_xy_on_an_r180_cell() -> None:
    """A pin at (8, -16) on an R180 cell sits at (-8, 16)."""
    sym = make_sym(pins=(Pin(id="A", side="N", dx=8, dy=-16, node=0),))
    assert pin_xy(sym, make_cell(orient="R180"), "A") == (-8, 16)


def test_cell_footprint_uses_the_row_variant_only_in_a_row_group() -> None:
    """The row footprint applies only to a cell that stands in a row group."""
    sym = make_sym(footprint=Box(0, 0, 10, 10), row_footprint=Box(0, 0, 20, 5))
    cell = make_cell()
    assert cell_footprint(replace(sym, row_group="g"), cell) == Box(0, 0, 20, 5)
    assert cell_footprint(sym, cell) == Box(0, 0, 10, 10)


def test_cell_anchor_uses_top_pin_else_bottom_pin() -> None:
    """The lane anchor is the top pin when set, else the bottom pin, else the origin."""
    sym = make_sym(
        pins=(
            Pin(id="A", side="N", dx=4, dy=-8, node=0),
            Pin(id="B", side="S", dx=-4, dy=8, node=0),
        ),
    )
    assert cell_anchor(sym, make_cell(top="A", bottom="B")) == (4, -8)
    assert cell_anchor(sym, make_cell(bottom="B")) == (-4, 8)
    assert cell_anchor(sym, make_cell()) == (0, 0)


def test_stair_room_is_whole_grids_apart_minus_one() -> None:
    """A stair has one turn row per whole grid between its ends, less the one it starts from."""
    assert stair_room(0, 20, 10) == 1
    assert stair_room(0, 10, 10) == 0
    assert stair_room(0, 19, 10) == 0
    assert stair_room(0, 30, 10) == 2


def test_overlaps_needs_shared_interior_and_not_a_touched_edge() -> None:
    """Drawn boxes overlap when their interiors meet; two boxes that only share an edge do not."""
    assert overlaps(Box(0, 0, 2, 2), Box(1, 1, 2, 2))
    assert not overlaps(Box(0, 0, 2, 2), Box(2, 0, 2, 2))


def test_a_markers_reach_is_rounded_to_the_grid_and_its_outline_stays_as_drawn() -> None:
    drawn: dict[Orientation, Box] = {"R0": Box(-6, -18, 12, 18)}
    boxes = marker_reach(drawn, 8)
    assert boxes.footprint == {"R0": Box(-8, -24, 16, 24)}
    assert boxes.drawn == drawn


def test_overlaps_counts_a_zero_width_box_strictly_inside_another() -> None:
    """A zero-width box strictly inside another overlaps it; one on its edge does not."""
    assert overlaps(Box(1, 0, 0, 2), Box(0, 0, 2, 2))
    assert not overlaps(Box(2, 0, 0, 2), Box(0, 0, 2, 2))
