"""The cut of a column taller than the page, planted on the README's gap case of the placement draft (layout-0280)."""

from __future__ import annotations

from options_fixtures import core_options

from fransys_layout.core import Facts, PlacementProblem, order_blocks
from fransys_layout.core.blocks import assign_blocks
from fransys_layout.core.cut import cut_pages
from fransys_layout.core.flow_values import Cell, Column, End, FlowGraph, Lane

from .blocks_fixtures import AREA
from .conftest import MARKERS
from .cut_fixtures import chain, elem


def test_a_two_lane_column_taller_than_the_page_is_cut_into_columns() -> None:
    """Two lanes of twelve 96 G cells make a column 1240 G tall on an 822 G page."""
    ids = [f"k{n}{i:02d}" for n in (0, 1) for i in range(12)]
    syms = tuple(elem(i, 40, 96) for i in ids)
    lanes = tuple(Lane(tuple(Cell(i, "R0", "n", "s") for i in ids[12 * n : 12 * n + 12]), 48 * n) for n in (0, 1))
    col = Column("c", lanes, (End("open"), End("open")), (End("open"), End("open")), 1240, 88)
    flow = FlowGraph((col,), (), (), (), ())
    nets = (*chain(ids[:12], "a"), *chain(ids[12:], "b"))
    prob = PlacementProblem(AREA, syms, nets, facts=Facts(far_ends=()))
    lists = order_blocks(
        assign_blocks(
            flow,
            prob,
            core_options(marker_boxes=MARKERS),
        ),
        flow,
        core_options(marker_boxes=MARKERS),
        prob,
        ("row_group", "net"),
    )
    result = cut_pages(
        lists,
        flow,
        prob,
        core_options(marker_boxes=MARKERS),
    )
    assert [c.id for c in result.flow.columns] == ["c#a", "c#b"]
    assert all(c.height <= 822 for c in result.flow.columns)
    assert [len(c.lanes) for c in result.flow.columns] == [2, 2]
