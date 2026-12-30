"""one_row: the throwaway one-row page that stages 2 and 4 measure with row_width."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest
from options_fixtures import core_options

from fransys_layout.core.flow_values import Attach, FlowGraph, Lane
from fransys_layout.core.geometry import column_extent
from fransys_layout.core.node_names import pin_node
from fransys_layout.core.pack import PlacedColumn, attachments
from fransys_layout.core.pack_row import RowSpec, row_width, solve_row
from fransys_layout.core.pack_sep import separation
from fransys_layout.core.rowspec import one_row
from fransys_layout.core.values import Box, Facts, PinRef, PlacementProblem
lazy from fransys_layout.core.sym_values import Sym

from .blocks_fixtures import AREA
from .pack_fixtures import boxpin_end, card, card_block, column, elem, free_block, lane, placed, with_pitches


def world(syms: list[Sym], cols: list[Any]) -> tuple[FlowGraph, PlacementProblem]:
    flow = FlowGraph(tuple(cols), (), (), (), ())
    return flow, PlacementProblem(AREA, tuple(syms), (), facts=Facts(far_ends=()))


def test_a_lone_column_measures_its_extent() -> None:
    syms = [elem("a", footprint=Box(-24, -16, 48, 32))]
    cols = [column("c1", lane("a"))]
    flow, prob = world(syms, cols)
    spec = one_row(("c1",), (free_block("f", ("c1",)),), flow, (prob, core_options()))
    lo, hi = column_extent(spec.syms, (Lane(spec.pcs["c1"].lanes[0], 0),))
    assert row_width(spec) == hi - lo == 48


def test_two_free_columns_are_the_first_reach_plus_separation_plus_the_second_reach() -> None:
    syms = [elem("a", footprint=Box(-24, -16, 48, 32)), elem("b", footprint=Box(-8, -16, 40, 32))]
    cols = [column("c1", lane("a")), column("c2", lane("b"))]
    flow, prob = world(syms, cols)
    options = core_options()
    spec = one_row(("c1", "c2"), (free_block("f", ("c1", "c2")),), flow, (prob, options))
    sep = separation(spec.pcs["c1"], spec.pcs["c2"], spec.syms, options)
    assert row_width(spec) == 24 + sep + 32


def test_a_room_counts_a_neighbour_at_its_height_and_is_never_added_to_the_justified_gap() -> None:
    flow, prob = world([elem("a", footprint=Box(-24, -16, 48, 32)), elem("b")], [column("c1", lane("a")), column("c2", lane("b"))])
    spec = one_row(("c1", "c2"), (free_block("f", ("c1",)), free_block("g", ("c2",))), flow, (prob, core_options()))
    for height, reach in ((16, 0), (24, 8)):  # the box ends at the top of b, then 8 below it
        roomy = replace(spec, rooms={("c1", "c2"): ((None, Attach("c1", 0, 0, PinRef("a", "n"), net="n"), Box(0, -8, 96, height)),)})
        assert (row_width(roomy), solve_row(roomy, 800)) == (24 + 96 + reach + 8, solve_row(spec, 800))


def test_a_card_block_measures_as_the_hand_built_row_spec() -> None:
    syms = [card("box", 3), elem("a", body=Box(-2, -16, 4, 32))]
    cols = [column(f"c{i}", lane("a"), head=boxpin_end("box", f"p{i}")) for i in (1, 2, 3)]
    names = tuple(c.id for c in cols)
    block = card_block("box", names, tuple((f"p{i}", "S") for i in (1, 2, 3)))
    flow, prob = world(syms, cols)
    options = core_options()
    got = one_row(names, (block,), flow, (prob, options))
    pcs = {c: placed(c, "a") for c in names}
    attach = attachments(tuple(cols), {block.id: block})
    want = with_pitches(RowSpec(names, (block,), pcs, {s.id: s for s in syms}, options, attach, {}))
    assert row_width(got) == row_width(want)
    assert got.attach == attach


def test_a_column_attached_on_the_far_edge_is_flipped() -> None:
    syms = [card("box", 2), elem("a")]
    cols = [column(f"c{i}", lane("a"), head=boxpin_end("box", f"p{i}")) for i in (1, 2)]
    block = card_block("box", ("c1", "c2"), (("p1", "N"), ("p2", "S")))
    flow, prob = world(syms, cols)
    spec = one_row(("c1", "c2"), (block,), flow, (prob, core_options()))
    assert isinstance(spec.pcs["c1"], PlacedColumn)
    assert (spec.pcs["c1"].flipped, spec.pcs["c2"].flipped) == (True, False)


def test_a_blocks_pin_pitches_are_the_same_in_every_window_of_its_columns() -> None:
    """R1153: the pitch of a free pin beside a column is a value of the block; a cut window never changes it."""
    syms = [card("box", 3), elem("a", footprint=Box(-24, -16, 48, 32))]
    cols = [column(f"c{i}", lane("a"), head=boxpin_end("box", f"p{i}")) for i in (1, 3)]
    block = card_block("box", ("c1", "c3"), tuple((f"p{i}", "S") for i in (1, 2, 3)))
    flow, prob = world(syms, cols)
    options = core_options(flip_turn="R180", label_gap=8, parallel_pitch=48, driver_first=True, arrow_sides=("E", "W"))
    whole = one_row(("c1", "c3"), (block,), flow, (prob, options)).pin_pitch
    assert whole
    assert one_row(("c1",), (block,), flow, (prob, options)).pin_pitch == whole
    assert one_row(("c3",), (block,), flow, (prob, options)).pin_pitch == whole


def test_a_reserve_of_a_pair_the_row_now_orders_the_other_way_is_skipped() -> None:
    """layout-0634: a re-cut may swap two columns a gap was reserved between; the stale reserve must not contradict the row's order."""
    flow, prob = world([elem("a"), elem("b")], [column("c2", lane("b")), column("c1", lane("a"))])
    spec = one_row(("c2", "c1"), (free_block("f", ("c2", "c1")),), flow, (prob, core_options()))
    assert row_width(replace(spec, reserves={("c1", "c2"): 3})) == row_width(spec)


@pytest.mark.rule("CARD-PIN-PAST-NEIGHBOUR")
@pytest.mark.parametrize("edge", ["S", "N"])
def test_a_free_card_pin_stands_a_grid_past_the_reach_of_each_neighbour_column(edge: str) -> None:
    """The pins p1 and p3 hold wide columns, p2 none: p2 stands clear of both, on either edge of the card."""
    syms = [card("box", 3, north=3 if edge == "N" else 0), elem("a", footprint=Box(-24, -16, 48, 32))]
    cols = [column(f"c{i}", lane("a"), head=boxpin_end("box", f"p{i}")) for i in (1, 3)]
    flow, prob = world(syms, cols)
    options = core_options()
    spec = one_row(("c1", "c3"), (card_block("box", ("c1", "c3"), tuple((f"p{i}", edge) for i in (1, 2, 3))),), flow, (prob, options))
    x, _ = solve_row(spec, AREA.w)
    p1, p2, p3 = (x[pin_node("box", f"p{i}")] for i in (1, 2, 3))
    assert min(p2 - p1, p3 - p2) >= 24 + options.wiring_grid
