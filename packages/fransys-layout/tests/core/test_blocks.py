"""Stage 2 on hand-built flows: members, groups, cards, fans and the estimates (P1.4 D)."""

from __future__ import annotations

from dataclasses import replace

import pytest
from options_fixtures import core_options

from fransys_layout.core.blocks import assign_blocks
from fransys_layout.core.blocks_members import column_group
from fransys_layout.core.cut_measured import block_widths
from fransys_layout.core.flow_values import Attach, BlockList, Cell, FlowGraph, Lane
from fransys_layout.core.hang_build import stack_extra
from fransys_layout.core.hang_levels import FLAGS
from fransys_layout.core.pack_row import row_width
from fransys_layout.core.rowspec import one_row
from fransys_layout.core.values import Box, Hints, MarkerBoxes, Options, Orientation, PinRef

from .blocks_fixtures import (
    AREA,
    box_case,
    box_sym,
    build,
    by_anchor,
    column,
    fan,
    flat,
    ids,
    loose,
    problem_of,
    sym,
)


def test_column_group_majority_with_the_tie_to_the_foot() -> None:
    syms = {s.id: s for s in (sym("a", "G1"), sym("b", "G2"), sym("n", None))}
    assert column_group(column("c1", "a", "b"), syms, {}) == "G2"  # one vote each: the foot's group
    assert column_group(column("c2", "b", "a"), syms, {}) == "G1"
    assert column_group(column("c3", "a", "a", "b"), syms, {}) == "G1"  # a majority beats the foot
    assert column_group(column("c4", "n", "n", "a"), syms, {}) == "G1"  # None votes not
    assert column_group(column("c5", "n"), syms, {}) is None
    block = flat(build([sym("a", "G1"), sym("b", "G2")], [column("c1", "a", "b")]))[0]
    assert block.group == "G2"


def test_attached_column_takes_its_card_whatever_its_group() -> None:
    syms = [box_sym("A1", "PLC", 2), sym("k1", "R1"), sym("k2", "R2")]
    cols = [column("c1", "k1", pin=("A1", "p1")), column("c2", "k2")]
    hints = Hints(group_order=("PLC", "R1", "R2"))
    lists = build(syms, cols, [fan("f1", "c1", "c2")], hints)
    blocks = flat(lists)
    assert [(b.kind, b.columns) for b in blocks] == [("box", ("c1",)), ("fan", ("c2",))]
    assert (blocks[0].group, blocks[0].anchor) == ("PLC", "A1")
    assert blocks[1].fan == "f1"  # the fan keeps only its free columns


def test_fan_takes_the_majority_group_of_its_legs() -> None:
    syms = [sym("s1", "B"), sym("s2", "A"), sym("s3", "A")]
    cols = [column("c1", "s1"), column("c2", "s2"), column("c3", "s3")]
    assert flat(build(syms, cols, [fan("f1", "c1", "c2", "c3")]))[0].group == "A"


@pytest.mark.rule("PARALLEL-FIRST-PLUMB")
def test_a_fan_block_votes_over_its_own_columns_only() -> None:
    """c1 left the fan for the card of A1; its legs no longer vote, so c2's group stands, not the tie's winner R1."""
    syms = [box_sym("A1", "PLC", 2), sym("k1", "R1"), sym("k2", "R2")]
    cols = [column("c1", "k1", pin=("A1", "p1")), column("c2", "k2")]
    hints = Hints(group_order=("PLC", "R1", "R2"))
    blocks = flat(build(syms, cols, [fan("f1", "c1", "c2")], hints))
    assert [(b.kind, b.group) for b in blocks] == [("box", "PLC"), ("fan", "R2")]


@pytest.mark.rule("PARALLEL-FIRST-PLUMB")
def test_a_fan_driven_by_a_box_pin_takes_the_box_group_before_the_vote() -> None:
    syms = [box_sym("A1", "PLC", 2), sym("k2", "R2"), sym("k3", "R2")]
    cols = [column("c2", "k2"), column("c3", "k3")]
    driven = replace(fan("f1", "c2", "c3"), drivers=(Attach(None, 0, 0, PinRef("A1", "p2"), net="n"),))
    blocks = flat(build(syms, cols, [driven], Hints(group_order=("PLC", "R2"))))
    assert [(b.kind, b.group) for b in blocks if b.kind == "fan"] == [("fan", "PLC")]


def test_fan_tie_goes_to_the_lowest_group_in_group_order_then_natural() -> None:
    syms = [sym("s1", "R11"), sym("s2", "R5")]
    cols = [column("c1", "s1"), column("c2", "s2")]
    fans = [fan("f1", "c1", "c2")]
    assert flat(build(syms, cols, fans, Hints(group_order=("R11", "R5"))))[0].group == "R11"
    assert flat(build(syms, cols, fans, Hints(group_order=("R5", "R11"))))[0].group == "R5"
    assert flat(build(syms, cols, fans))[0].group == "R5"  # no order: natural, R5 before R11


def test_blocks_come_in_group_order_then_natural_key() -> None:
    syms, cols = loose("B", "A", "B")
    assert ids(build(syms, cols, hints=Hints(group_order=("A", "B")))) == ["c2", "c1", "c3"]
    syms, cols = loose("A", "A", "A", "A", "A", "A", "A", "A", "A", "A")
    assert ids(build(syms, cols)) == [f"c{i}" for i in range(1, 11)]  # c2 before c10


def test_a_problem_gets_one_list_and_the_empty_flow_an_empty_one() -> None:
    """R6173: a problem is one drawing set, so its blocks are one list in group order."""
    syms = [sym("s1", "A"), sym("s2", "A")]
    lists = build(syms, [column("c1", "s1"), column("c2", "s2")])
    assert [b.columns for b in lists.blocks] == [("c1",), ("c2",)]
    assert build([], []) == BlockList(())


def test_a_card_keeps_its_columns_in_pin_order_and_its_edges() -> None:
    syms, cols = box_case(16, 94, north=8)
    lists = build(syms, cols)
    card = flat(lists)[0]
    assert card.columns == tuple(f"c{i}" for i in range(1, 17))
    assert dict(card.pin_edges) == {f"p{i}": "N" if i <= 8 else "S" for i in range(1, 17)}
    assert lists.findings == ()


def test_card_overfull_spilled_columns_become_free_blocks_with_a_finding() -> None:
    syms, cols = box_case(40, 64, north=20)
    lists = build(syms, cols)
    blocks = by_anchor(lists)
    spilled = {"c18", "c19", "c20", "c38", "c39", "c40"}
    assert set(blocks["A1"].columns) == {f"c{i}" for i in range(1, 41)} - spilled
    assert len(blocks) == 1 + len(spilled)
    for c in spilled:
        free = blocks[c]
        assert (free.kind, free.columns, free.anchor, free.group) == ("column", (c,), None, "CH")
    assert [(f.code, f.subject) for f in lists.findings] == [("CARD_OVERFULL", "A1")]


def test_a_cards_spilled_columns_stand_right_after_it_with_no_page_break() -> None:
    syms, cols = box_case(40, 64, north=20)
    lists = build([*syms, sym("z1", "Z")], [*cols, column("z", "z1")])
    assert ids(lists) == ["A1", "c18", "c19", "c20", "c38", "c39", "c40", "z"]
    assert not any(b.forced_break_before for b in flat(lists))


def test_a_stranded_pin_starts_its_columns_page() -> None:
    syms, cols = box_case(40, 64, north=20)
    problem = replace(problem_of(syms), stranded=frozenset({PinRef("A1", "p20")}))
    lists = assign_blocks(FlowGraph(tuple(cols), (), (), (), ()), problem, core_options())
    assert [b.columns[0] for b in lists.blocks if b.forced_break_before] == ["c20"]


def test_a_blocks_width_is_the_row_width_of_its_current_columns() -> None:
    syms, cols = loose("A", "A", "A")
    block = flat(build(syms, cols, [fan("f1", "c1", "c2", "c3")]))[0]
    flow, problem, options = FlowGraph(tuple(cols), (), (), (), ()), problem_of(syms), core_options()
    whole = block_widths([block], flow, problem, options, {})[block.id]
    assert whole == row_width(one_row(block.columns, (block,), flow, problem, options)) > 0
    cut = replace(block, columns=block.columns[:1])
    assert block_widths([cut], flow, problem, options, {})[block.id] < whole


def test_estimates_height_and_keep_whole() -> None:
    syms, cols = box_case(4, 64)
    card = flat(build(syms, cols))[0]
    assert card.height_est == 32 + 32 + 8  # box body, the tallest column on the one edge, a wire
    assert card.keep_whole
    syms, cols = loose("A", "A")
    fanned = flat(build(syms, cols, [fan("f1", "c1", "c2")]))[0]
    assert (fanned.height_est, fanned.keep_whole) == (32 + 2 * 8 * 1, False)
    two = replace(cols[0], lanes=(cols[0].lanes[0], Lane((Cell("s2", "R0", None, None),), 40)))
    assert flat(build(syms, [two, cols[1]]))[0].keep_whole  # a multi-lane column is kept whole
    assert not flat(build(syms, cols))[0].keep_whole


def _fitted(pins: set[str]) -> Options:
    """The options of the DI16 case: every flag kind fitted at each of `pins` of the card, a box deeper than the plain marker."""
    views: dict[Orientation, Box] = {o: Box(-8, 4, 16, 40) for o in ("R0", "R90", "R180", "R270")}
    return replace(core_options(), marker_boxes={(PinRef("A1", p), k): MarkerBoxes(views, views) for p in pins for k in sorted(FLAGS)})


@pytest.mark.parametrize("n", [4, 11, 32])
def test_a_card_whose_pins_hang_no_marker_forecasts_no_stack(n: int) -> None:
    syms, cols = box_case(n, 64, north=n // 2)
    pins = {p.id for p in syms[0].pins}
    options = _fitted(pins)
    assert stack_extra(syms[0], options, set()) > 0  # the table alone stacks: the defect's input
    assert stack_extra(syms[0], options, pins) == 0
    flow, problem = FlowGraph(tuple(cols), (), (), (), ()), problem_of(syms)
    heights = [next(b for b in assign_blocks(flow, problem, o).blocks if b.holds_box).height_est for o in (options, core_options())]
    assert heights[0] == heights[1]


@pytest.mark.parametrize("low", ["k10", "k9"])
def test_free_blocks_stand_by_symbol_rank_not_id_text(low: str) -> None:
    """RANK-INVARIANCE R0: the column of the lower-ranked symbol comes first, whatever its id text."""
    syms = [replace(sym(k, "A"), rank=0 if k == low else 1) for k in ("k10", "k9")]
    cols = [column("c:k10", "k10"), column("c:k9", "k9")]
    assert ids(build(syms, cols))[0] == f"c:{low}"


def test_a_card_and_a_free_column_share_one_rank_order() -> None:
    syms = [replace(box_sym("A1", "G", 1), rank=1), replace(sym("k1", "G"), rank=1), replace(sym("k2", "G"), rank=0)]
    cols = [column("c:k1", "k1", pin=("A1", "p1")), column("c:k2", "k2")]
    assert [b.anchor or b.columns[0] for b in flat(build(syms, cols))] == ["c:k2", "A1"]


def test_equal_ranks_tie_by_natural_key() -> None:
    syms = [replace(sym(k, "A"), rank=0) for k in ("k10", "k9")]
    cols = [column("c:k10", "k10"), column("c:k9", "k9")]
    assert ids(build(syms, cols)) == ["c:k9", "c:k10"]


@pytest.mark.parametrize("low", ["A10", "A9"])
def test_cards_with_no_column_stand_by_box_rank_not_id_text(low: str) -> None:
    syms = [replace(box_sym(k, "PLC", 1), rank=0 if k == low else 1) for k in ("A10", "A9")]
    flow = FlowGraph((), (), (), (), ("A10", "A9"))
    unit = assign_blocks(flow, problem_of(syms, None, AREA), core_options())
    assert next(b.anchor for b in unit.blocks) == low
