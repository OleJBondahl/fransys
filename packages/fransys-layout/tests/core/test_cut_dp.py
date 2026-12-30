"""The row and page DP on hand-built problems: wraps, cards, forced breaks, fill, P2, widths.

A page holds 1280 x 822 G inside the 16 G margins. Sizes are in G; the designation label is
Size(16, 8) and a column symbol's reach is its footprint (hard, so no stagger) unless a test says.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from fractions import Fraction
from typing import Any
lazy from collections.abc import Sequence

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from options_fixtures import core_options
from turn_fixtures import refit

from fransys_layout.core import Box, Hints, Sym
from fransys_layout.core.cut_costs import Boundary, Item, cut_cost
from fransys_layout.core.cut_dp import Cut, _unbreakable, page_findings, pages, row_sizes
from fransys_layout.core.cut_ends import rows_of as plan_rows
from fransys_layout.core.flow_values import Block
lazy from fransys_layout.core.flow_values import CutResult

from .conftest import MARKERS
from .cut_fixtures import box_sym, cut_of, elem, net, side
from .pack_fixtures import card


def rows_of(result: CutResult) -> list[list[tuple[str, ...]]]:
    return [[row.columns for row in p.rows] for p in result.spec.pages]


def test_wide_fan_wraps_to_a_second_row_of_the_same_page() -> None:
    """Thirteen 150 G columns total 1950 G, over the 1280 G row; the fan wraps, it does not page."""
    legs = [f"l{i:02d}" for i in range(12)]
    syms = [elem("src", 150), *(elem(leg, 150) for leg in legs)]
    result = cut_of(syms, [net("bus", "src.s", *(f"{leg}.n" for leg in legs))])
    (page,) = result.spec.pages
    assert len(page.rows) == 2


def test_card_block_is_never_split_across_rows() -> None:
    """Four 320 G coils on a card are over the 1280 G row; cut by column they would split."""
    syms = [card("box", 4, north=2), *(elem(f"k{i}", 320) for i in range(1, 5))]
    result = cut_of(syms, [net(f"c{i}", f"box.p{i}", f"k{i}.n") for i in range(1, 5)])
    (block,) = (b for b in result.blocks.blocks)
    (page,) = result.spec.pages
    assert block.keep_whole
    assert [set(row.columns) for row in page.rows] == [{c.id for c in result.flow.columns}]


def pair_case(c_height: int) -> list[Sym]:
    """Columns A B C D in this order; p joins B and C. A and B fill a row, C cannot join it."""
    return [
        elem("a0", 600, 180, "G1"),
        elem("a1", 600, 180, "G1"),
        side("b", 600, 400, "G2"),
        side("c", 600, c_height, "G2"),
        elem("d0", 200, 200, "G3"),
        elem("d1", 200, 200, "G3"),
    ]


PAIR_NETS = [net("ra", "a0.s", "a1.n"), net("p", "b.e", "c.e"), net("rd", "d0.s", "d1.n")]
PAIR_ORDER = Hints(group_order=("G1", "G2", "G3"))


def test_a_page_cut_through_a_two_pin_net_is_not_taken_when_a_row_cut_holds_it() -> None:
    """C is short, so a second row below A and B holds it: the pair stays on page 1."""
    result = cut_of(pair_case(200), PAIR_NETS, hints=PAIR_ORDER)
    assert rows_of(result) == [[("c:a0", "c:b"), ("c:c",)], [("c:d0",)]]


def test_the_same_page_cut_wins_when_the_pair_violation_costs_nothing() -> None:
    """Can fail: without the P2 weight page 1 takes C and the page cut goes through the C to D pair."""
    syms = [
        elem("a0", 600, 180, "G1"),
        elem("a1", 600, 180, "G1"),
        elem("b", 600, 400, "G2"),
        replace(side("c", 200, 180, "G2"), rank=1),  # a builder's ranks: a full tie would decide b against c
        replace(side("d0", 1200, 200, "G3"), rank=2),
        replace(elem("d1", 1200, 200, "G3"), rank=3),
    ]
    nets = [net("ra", "a0.s", "a1.n"), net("p", "c.e", "d0.e"), net("rd", "d0.s", "d1.n")]
    held, cut = (
        rows_of(cut_of(syms, nets, hints=PAIR_ORDER, options=core_options(marker_boxes=MARKERS, **weights))) for weights in ({}, {"w_violation": 0.0})
    )
    assert held == [[("c:a0", "c:b")], [("c:c",), ("c:d0",), ("c:d1",)]]
    assert cut == [[("c:a0", "c:b"), ("c:c",)], [("c:d0",), ("c:d1",)]]


def test_a_page_cut_through_a_two_pin_net_is_taken_when_no_row_cut_can_hold_it() -> None:
    """C is 400 G tall, so no second row can hold it: the page cut through the pair is left."""
    result = cut_of(pair_case(400), PAIR_NETS, hints=PAIR_ORDER)
    where = {c: p.page for p in result.spec.pages for r in p.rows for c in r.columns}
    assert (where["c:b"], where["c:c"]) == (1, 2)


def fill_syms() -> list[Sym]:
    """Column A is small; column B is too wide to share a row with A and too tall for a second."""
    return [
        elem("a0", 100, 50, "G1"),
        elem("a1", 100, 50, "G1"),
        elem("b0", 1200, 346, "G2"),
        elem("b1", 1200, 346, "G2"),
    ]


FILL_NETS = [net("ra", "a0.s", "a1.n"), net("rb", "b0.s", "b1.n")]


def test_a_page_under_the_minimum_fill_is_refused_unless_it_is_the_last() -> None:
    """A alone is page 1 at 1% fill and no other cut exists: kept and reported, never raised."""
    a_first = Hints(group_order=("G1", "G2"))
    thin = cut_of(fill_syms(), FILL_NETS, hints=a_first)
    assert [f.code for f in thin.spec.findings] == ["FILL_UNDER_MIN"]
    assert thin.spec.findings[0].page == 1
    text = thin.spec.findings[0].text
    assert re.fullmatch(
        r"unit \S*, block \S+: page filled 1% \(below min_fill 25%\): "
        r"no cut of the blocks fills it more",
        text,
    ), text
    relaxed = cut_of(
        fill_syms(),
        FILL_NETS,
        hints=a_first,
        options=core_options(
            marker_boxes=MARKERS,
            min_fill=0.0,
        ),
    )
    assert relaxed.spec.findings == ()  # can fail: only min_fill differs
    assert rows_of(relaxed) == [[("c:a0",)], [("c:b0",)]]
    a_last = cut_of(fill_syms(), FILL_NETS, hints=Hints(group_order=("G2", "G1")))
    assert rows_of(a_last) == [[("c:b0",)], [("c:a0",)]]
    assert a_last.spec.findings == ()


def test_a_row_that_stage_5_packs_wider_than_the_page_is_wrapped() -> None:
    """17 columns of 65 G wrap after 16: the pack modules put them further apart than their sum."""
    syms = [elem(f"{s}{i:02d}", 65) for i in range(17) for s in "ab"]
    nets = [net(f"n{i:02d}", f"a{i:02d}.s", f"b{i:02d}.n") for i in range(17)]
    (page,) = cut_of(syms, nets).spec.pages
    assert [len(row.columns) for row in page.rows] == [16, 1]


def card_row(left: int, right: int, width: int = 64) -> list[int]:
    """Box A1 with 16 columns of `width` G between free columns of `left` and `right` G."""
    syms = [box_sym(16), *(elem(f"k{i:02d}", width, 32, "CH") for i in range(1, 17))]
    for name, w, group in (("f", left, "FR"), ("g", right, "GR")):
        syms += [elem(f"{name}{n}", w, 32, group) for n in (0, 1)]
    nets = [net(f"n{i:02d}", f"A1.p{i}", f"k{i:02d}.n") for i in range(1, 17)]
    nets += [net("fr", "f0.s", "f1.n"), net("gr", "g0.s", "g1.n")]
    hints = Hints(group_order=("FR", "PLC", "CH", "GR"))
    (page,) = cut_of(syms, nets, hints=hints).spec.pages
    return [len(row.columns) for row in page.rows]


def test_free_columns_either_side_of_a_card_share_its_row_while_stage_5_packs_it_into_the_page() -> None:
    """Free columns join the card's row exactly while the pack modules' width fits the page."""
    got = (card_row(48, 64), card_row(60, 64), card_row(16, 16, width=65))
    assert got == ([18], [17, 1], [1, 16, 1])


def test_neighbours_whose_texts_stagger_pack_at_the_narrow_pitch_but_the_row_counts_the_full_reach() -> None:
    """Texts 100 G wide round a 56 G body stagger: soft meets soft, so the pitch is 88 G, not 112.

    14 columns span 13 * 88 + 100 = 1244, 15 span 1332 (the row counts the full text at its ends).
    """
    syms = [refit(elem(f"{p}{i:02d}", 56), footprint=Box(-50, -16, 100, 32)) for i in range(20) for p in "ab"]
    nets = [net(f"n{i:02d}", f"a{i:02d}.s", f"b{i:02d}.n") for i in range(20)]
    staggered = cut_of(
        syms,
        nets,
        options=core_options(
            marker_boxes=MARKERS,
        ),
    ).spec.pages
    assert [len(row.columns) for row in staggered[0].rows] == [14, 6]


def test_a_single_block_wider_than_the_page_is_cut_as_a_row_of_its_own() -> None:
    """A column 1400 G wide is a row of its own; the cut returns and the next column wraps."""
    syms = [elem("w0", 1400, 32, "G1"), elem("w1", 1400, 32, "G1"), elem("s0", 100, 32, "G2")]
    syms.append(elem("s1", 100, 32, "G2"))
    nets = [net("a", "w0.s", "w1.n"), net("b", "s0.s", "s1.n")]
    result = cut_of(syms, nets, hints=Hints(group_order=("G1", "G2")))
    assert rows_of(result)[0][0] == ("c:w0",)
    assert {c for r in rows_of(result) for row in r for c in row} == {"c:w0", "c:s0"}


def test_a_row_stands_under_the_first_while_it_fits_whatever_its_height() -> None:
    """R3173: y is 350 G tall, x 300 G: both fit one 822 G page, so y is the second row of page 1."""
    syms = [side("x", 700, 300), side("y", 700, 350)]
    nets = [net("m", "x.e", "y.e")]
    together = cut_of(syms, nets, options=core_options(marker_boxes=MARKERS, min_fill=0.0))
    assert rows_of(together) == [[("c:x",), ("c:y",)]]


def test_an_exact_tie_between_two_splits_gives_the_earlier_page_more_rows() -> None:
    """Three equal columns, two to a page: 2|1 and 1|2 cost the same; the tie is 2|1 (R1685)."""
    syms = [elem(f"t{i}", 500, 700) for i in range(3)]
    assert rows_of(cut_of(syms, [])) == [[("c:t0", "c:t1")], [("c:t2",)]]


@dataclass(frozen=True)
class _Old:
    """The `Fraction` DP's row state: the oracle the integer DP must reproduce, ties included."""

    cost: Fraction
    height: int
    area: int
    start: int
    prev: _Old | None


def _old_extend(cut: Cut, prev: _Old, s: int, j: int, fit: tuple[int, int]) -> _Old | None:
    total = prev.height + fit[1] + (cut.options.row_gap if prev.height else 0)
    if total > cut.page_h and (prev.height or not _unbreakable(cut, s, j)):
        return None
    cost = prev.cost + Fraction(cut.options.w_row)
    if prev.height:
        cost += Fraction(cut_cost(cut.bounds[s - 1], cut.options, page=False))
    return _Old(cost, total, prev.area + fit[0] * fit[1], s, prev if prev.height else None)


def _old_rows(cut: Cut, i: int) -> list[dict[int, _Old]]:
    sizes = row_sizes(cut)
    states: list[dict[int, _Old]] = [{} for _ in cut.seq]
    for j in range(i, len(cut.seq)):
        found = [
            st
            for s, fit in zip(range(j, i - 1, -1), sizes[j], strict=False)
            if fit
            for prev in ([_Old(Fraction(0), 0, 0, i, None)] if s == i else states[s - 1].values())
            if (st := _old_extend(cut, prev, s, j, fit)) is not None
        ]
        best: dict[int, _Old] = {}
        for st in found:
            if st.height not in best or best[st.height].cost > st.cost:
                best[st.height] = st
        states[j] = best
    return states


def _old_pick(cut: Cut, states: dict[int, _Old], *, last: bool) -> tuple[tuple[int, Fraction], _Old] | None:
    pick = None
    for row in states.values():
        area = Fraction(row.area, cut.page_w * cut.page_h)
        thin = int(row.area / (cut.page_w * cut.page_h) < cut.options.min_fill and not last)
        cost = row.cost + (0 if last else Fraction(cut.options.w_f) * (1 - area) ** 2)
        if pick is None or (thin, cost) < pick[0]:
            pick = ((thin, cost), row)
    return pick


def _old_pages(cut: Cut) -> list[tuple[int, int, _Old]] | None:
    n, opts = len(cut.seq), cut.options
    best: list[tuple[tuple[int, Fraction], int, _Old | None]] = [((n + 1, Fraction(0)), -1, None)] * (n + 1)
    best[0] = ((0, Fraction(0)), -1, None)
    forced = {b for b in range(n - 1) if cut.seq[b + 1].forced_break_before}
    for i in range(n):
        if best[i][0][0] > n:
            continue
        states = _old_rows(cut, i)
        cost_in = Fraction(cut_cost(cut.bounds[i - 1], opts, page=True)) if i > 0 else Fraction(0)
        for k in range(i, n):
            if k - 1 in forced and k > i:
                break
            last = k == n - 1 or k in forced
            if (pick := _old_pick(cut, states[k], last=last)) is None:
                continue
            (thin, cost), row = pick
            total = (best[i][0][0] + thin, best[i][0][1] + cost + Fraction(opts.w_p) + cost_in)
            if total <= best[k + 1][0]:
                best[k + 1] = (total, i, row)
    out: list[tuple[int, int, _Old]] = []
    k = n
    while k > 0:
        _, i, row = best[k]
        if row is None:
            return None
        out.append((i, k - 1, row))
        k = i
    return out[::-1]


def _shape(plan: Sequence[tuple[int, int, Any]]) -> list[tuple[int, int, int, int, tuple[int, ...]]]:
    """Per page: first, last, height, area, and the start of each row."""
    out: list[tuple[int, int, int, int, tuple[int, ...]]] = []
    for i, k, row in plan:
        starts: list[int] = []
        cur = row
        while cur is not None:
            starts.append(cur.start)
            cur = cur.prev
        out.append((i, k, row.height, row.area, tuple(starts[::-1])))
    return out


_WEIGHT = st.sampled_from([0.0, 0.05, 0.1, 0.3, 0.5, 1.0, 2.0, 3.0, 1e6])


@st.composite
def _cuts(draw: st.DrawFn) -> Cut:
    n = draw(st.integers(1, 7))
    at, items, blocks, bounds = 0, [], {}, []
    for i in range(n):
        at += draw(st.integers(60, 700))
        forced = i > 0 and draw(st.integers(0, 5)) == 0
        items.append(
            Item(f"b{i}", f"c{i}", draw(st.integers(20, 400)), whole=False, forced_break_before=forced, at=at, lead=60, tail=60, seat="none")
        )
        blocks[f"b{i}"] = Block(f"b{i}", "column", (f"c{i}",), None, None, None, 40, keep_whole=False, forced_break_before=False, seat="none")
        arrows, tags, pairs = (draw(st.integers(0, 3)) for _ in range(3))
        bounds.append(Boundary(arrows, tags, pairs, (), ()))
    names = ("w_row", "w_p", "w_f", "w_ref", "w_arrow", "w_tag", "w_violation")
    options = core_options(marker_boxes=MARKERS, min_fill=draw(st.sampled_from([0.0, 0.2, 0.5])), **{name: draw(_WEIGHT) for name in names})
    return Cut(items, bounds[:-1], blocks, draw(st.sampled_from([640, 1280])), draw(st.sampled_from([300, 822])), options)


@settings(max_examples=400, deadline=None)
@given(_cuts())
def test_the_exact_integer_dp_gives_the_plan_of_the_fraction_oracle(cut: Cut) -> None:
    """The cut DP's plan equals the plain `Fraction` DP's, ties included, for any float weights (R1685)."""
    assert _shape(pages(cut) or []) == _shape(_old_pages(cut) or [])


def _set_cut(n: int, step: int, members: range | tuple[int, ...], height: int = 40, *, group: bool = False) -> Cut:
    """`n` one-column blocks `step` G apart on a 1280 x 822 G page; the items in `members` hold one together set "u"."""
    items = [
        Item(
            f"b{i}",
            f"c{i}",
            height,
            whole=False,
            forced_break_before=False,
            at=step * i + 60,
            lead=60,
            tail=60,
            seat="none",
            together_key=None if group else "u" if i in members else None,
            sheet=("u",) if group and i in members else None,
        )
        for i in range(n)
    ]
    blocks = {
        f"b{i}": Block(f"b{i}", "column", (f"c{i}",), None, None, None, height, keep_whole=False, forced_break_before=False, seat="none")
        for i in range(n)
    }
    return Cut(items, [Boundary(0, 0, 0, (), ())] * (n - 1), blocks, 1280, 822, core_options(marker_boxes=MARKERS, min_fill=0.0))


def _rows(cut: Cut) -> list[list[int]]:
    """The item indices of each row, page after page."""
    plan = pages(cut) or []
    row = plan_rows(plan)
    return [[q for q in range(i, k + 1) if row[q] == r] for i, k, _ in plan for r in sorted({row[q] for q in range(i, k + 1)})]


@pytest.mark.rule("UNIT-OUTLINE")
def test_a_together_set_over_several_blocks_stands_in_one_row_when_a_row_holds_it() -> None:
    """Twelve 150 G columns need two rows; the set of the last six (870 G) stands whole in one of them (K1-BOX-SPLIT-ROW)."""
    rows = _rows(_set_cut(12, 150, range(6, 12)))
    assert len(rows) == 2
    assert [r for r in rows if set(r) & set(range(6, 12))] == [list(range(6, 12))]


def test_two_items_held_apart_stand_on_two_pages_though_one_page_holds_both() -> None:
    cut = _set_cut(4, 150, ())
    assert len(pages(cut) or []) == 1
    plan = pages(replace(cut, apart=[frozenset({1, 2})])) or []
    assert [(i, k) for i, k, _ in plan] == [(0, 1), (2, 3)]


def test_a_together_set_wider_than_the_room_breaks_like_a_wide_fan() -> None:
    """A set of ten 150 G columns (1470 G) is wider than the 1120 G room, so the cut breaks it and still plans."""
    cut = _set_cut(12, 150, range(2, 12))
    assert cut.loose[2:] == (True,) * 10
    assert len([r for r in _rows(cut) if set(r) & set(range(2, 12))]) == 2


def test_a_together_set_taller_than_the_page_breaks_and_the_cut_still_plans() -> None:
    """Two 900 G columns of one set are taller than the 822 G page: the set breaks, one column a page, never one overfull row."""
    cut = _set_cut(2, 150, (0, 1), height=900)
    assert cut.loose == (True, True)
    assert _rows(cut) == [[0], [1]]


def test_a_set_no_row_holds_is_named_once_per_page_with_its_cause() -> None:
    """OUTLINE_SPLIT once per set and page for a set no row holds; a set split only by a foreign column says nothing."""
    wide = _set_cut(12, 150, range(2, 12))
    apart = _set_cut(3, 700, (0, 2))
    found = [(f.code, f.subject, f.text.rsplit(": ", 1)[1]) for cut in (wide, apart) for f in page_findings(cut, pages(cut) or [], 1, "x")]
    assert found == [
        ("OUTLINE_SPLIT", "u", "no row holds them"),
    ]


def test_a_sheet_split_over_pages_is_one_overflow_warning_not_an_outline_split() -> None:
    """SHEET-HINT: two 900 G columns of a sheet stand on two pages: one SHEET_OVERFLOWS naming both pages."""
    kept = _set_cut(2, 150, (0, 1), height=900, group=True)
    found = [(f.code, f.subject, f.page) for f in page_findings(kept, pages(kept) or [], 1, "x")]
    assert found == [("SHEET_OVERFLOWS", "u", 1)]
    assert "=u does not fit one page (pages 1, 2): make the group smaller" in page_findings(kept, pages(kept) or [], 1, "x")[0].text


def test_a_sheet_one_page_holds_is_not_cut_by_a_page_end() -> None:
    """SHEET-HINT: three 400 G rows fit two to a page; a sheet of the last two takes the second page whole."""
    plain, kept = _set_cut(3, 700, (), height=400), _set_cut(3, 700, (1, 2), height=400, group=True)
    assert [(i, k) for i, k, _ in pages(plain) or []] == [(0, 1), (2, 2)]
    assert [(i, k) for i, k, _ in pages(kept) or []] == [(0, 0), (1, 2)]


def _grouped(groups: str, height: int = 220) -> Cut:
    """One block of `height` G per letter, one per row; a letter other than "x" is its item's sheet."""
    cut = _set_cut(len(groups), 1200, (), height=height, group=True)
    return replace(cut, seq=[replace(it, sheet=(g,) if g != "x" else None) for it, g in zip(cut.seq, groups, strict=True)])


def test_two_kept_spans_that_interleave_still_plan_and_the_later_one_is_split() -> None:
    """R6619: a page holds three rows; a's blocks 0-2 stay together, b's 1-3 cannot also, and only b is named."""
    cut = _grouped("abab")
    plan = pages(cut) or []
    assert [(i, k) for i, k, _ in plan] == [(0, 2), (3, 3)]
    assert [(f.code, f.subject) for f in page_findings(cut, plan, 1, "x")] == [("SHEET_OVERFLOWS", "b")]


def test_interleaved_kept_spans_that_one_page_holds_move_to_it_together() -> None:
    """R6619: the spans of a and b merge to blocks 1-4, which one page holds, so no page end falls inside them."""
    cut = _grouped("xabab", height=180)
    assert [(i, k) for i, k, _ in pages(cut) or []] == [(0, 0), (1, 4)]
    assert page_findings(cut, pages(cut) or [], 1, "x") == ()
