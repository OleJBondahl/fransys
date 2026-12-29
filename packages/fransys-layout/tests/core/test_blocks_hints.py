"""Stage 2 authored hints: order_pairs (P1.4 E) and the sheets (SHEET-HINT)."""

from __future__ import annotations

from collections import Counter
from dataclasses import replace

from options_fixtures import core_options

from fransys_layout.core import Box, Size
from fransys_layout.core.blocks_hints import gather_sheets, spilled_first, together_sets
from fransys_layout.core.cut_costs import column_items
from fransys_layout.core.cut_pack import Pack
from fransys_layout.core.flow_values import BlockList, FlowGraph
from fransys_layout.core.values import Hints, OutlineRoom

from .blocks_fixtures import build, flat, ids, loose, problem_of


def test_order_pairs_moves_a_block_right_after_the_one_it_follows() -> None:
    syms, cols = loose("A", "B", "C")
    order = ("A", "B", "C")
    pairs = (("C", "A"),)
    assert ids(build(syms, cols, hints=Hints(group_order=order, order_pairs=pairs))) == [
        "c2",
        "c3",
        "c1",
    ]
    by_symbol = Hints(group_order=order, order_pairs=(("s3", "s1"),))
    assert ids(build(syms, cols, hints=by_symbol)) == ["c2", "c3", "c1"]
    unknown = Hints(group_order=order, order_pairs=(("A", "C"), ("A", "zz")))
    assert ids(build(syms, cols, hints=unknown)) == ["c1", "c2", "c3"]


def test_a_hint_name_is_never_a_block_id() -> None:
    syms, cols = loose("A", "B", "C")
    block_id = flat(build(syms, cols))[0].id
    hints = Hints(group_order=("A", "B", "C"), order_pairs=((flat(build(syms, cols))[2].id, block_id),))
    assert ids(build(syms, cols, hints=hints)) == ["c1", "c2", "c3"]


def test_order_pairs_cycle_settles_with_no_finding() -> None:
    syms, cols = loose("A", "B", "C")
    hints = Hints(group_order=("A", "B", "C"), order_pairs=(("A", "B"), ("B", "A")))
    assert build(syms, cols, hints=hints).findings == ()


def test_a_sheet_gathers_its_blocks_between_two_page_breaks() -> None:
    syms, cols = loose("A", "B", "A", "C")
    blocks = flat(build(syms, cols, hints=Hints()))
    got = gather_sheets(blocks, (("A", "zz"),))
    assert [b.group for b in got] == ["A", "A", "B", "C"]
    assert [b.forced_break_before for b in got] == [False, False, True, False]
    assert gather_sheets(blocks, ()) == blocks


def test_a_break_stands_at_every_change_of_sheet_and_no_run_takes_one() -> None:
    syms, cols = loose("B", "A", "B", "A", "C")
    got = gather_sheets(flat(build(syms, cols)), (("A",), ("B",)))
    runs = [b.group for b in got]
    assert Counter(runs) == {"A": 2, "B": 2, "C": 1}
    assert [b.forced_break_before for b in got] == [i > 0 and runs[i - 1] != g for i, g in enumerate(runs)]


def test_together_sets_name_the_frames() -> None:
    syms, _ = loose("A", "B")
    frame = ("U", frozenset(s.id for s in syms))
    problem = problem_of(syms, Hints(sheets=(("A", "B"),), frames=(frame,)))
    room = OutlineRoom(4, Box(2, 2, 8, 4), Size(64, 48))
    got = together_sets(problem, replace(core_options(), outline=room))
    assert [name for name, _ in got] == ["U"]
    assert together_sets(problem, core_options()) == ()


def test_a_column_is_on_the_sheet_of_its_block_not_of_a_symbol_it_holds() -> None:
    """R6595: a symbol of group A in group B's block leaves the column off A's sheet, so no kept span crosses a run."""
    syms, cols = loose("A", "B")
    blocks = [replace(b, group="B") for b in flat(build(syms, cols))]
    flow = FlowGraph(tuple(cols), (), (), (), ())
    packed = {c.id: Pack(0, 0, 0) for c in cols}
    got = column_items(BlockList(tuple(blocks)), flow, core_options(), packed, ((), (("A",), ("B",))))
    assert [item.sheet for item in got] == [("B",), ("B",)]


def test_spilled_first_keeps_an_authored_break_on_a_later_spilled_block() -> None:
    syms, cols = loose("A", "B", "C")
    blocks = flat(build(syms, cols))
    marked = [blocks[0], replace(blocks[1], forced_break_before=True), blocks[2]]
    assert [b.forced_break_before for b in spilled_first(marked)] == [True, True, False]
