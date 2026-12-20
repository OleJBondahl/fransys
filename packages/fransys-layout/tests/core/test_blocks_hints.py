"""Stage 2 authored hints: order_pairs (P1.4 E) and break_before (PAGE-BREAK-HINT)."""

from __future__ import annotations

from dataclasses import replace

from options_fixtures import core_options

from fransys_layout.core import Box, Size
from fransys_layout.core.blocks_hints import spilled_first, together_sets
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
    assert build(syms, cols, hints=hints)[0].findings == ()


def test_break_before_flags_the_first_block_of_each_named_group_only() -> None:
    syms, cols = loose("A", "B", "C")
    hints = Hints(group_order=("A", "B", "C"), break_before=("B", "zz"))
    assert [b.forced_break_before for b in flat(build(syms, cols, hints=hints))] == [False, True, False]
    assert not any(b.forced_break_before for b in flat(build(syms, cols)))


def test_together_sets_name_each_kept_group_before_the_frames() -> None:
    """LAYOUT-KEEP-TOGETHER: a kept group's symbols make one set, ahead of a unit frame that holds them."""
    syms, _ = loose("A", "B")
    frame = ("U", frozenset(s.id for s in syms))
    problem = problem_of(syms, Hints(keep_together=("A", "zz"), frames=(frame,)))
    room = OutlineRoom(4, Box(2, 2, 8, 4), Size(64, 48))
    got = together_sets(problem, replace(core_options(), outline=room))
    assert [name for name, _ in got] == ["A", "zz", "U"]
    assert got[0][1] == frozenset(s.id for s in syms if s.group == "A")
    assert got[1][1] == frozenset()
    assert [name for name, _ in together_sets(problem, core_options())] == ["A", "zz"]


def test_spilled_first_keeps_an_authored_break_on_a_later_spilled_block() -> None:
    syms, cols = loose("A", "B", "C")
    blocks = flat(build(syms, cols))
    marked = [blocks[0], replace(blocks[1], forced_break_before=True), blocks[2]]
    assert [b.forced_break_before for b in spilled_first(marked)] == [True, True, False]
