"""P5-G plants: a card with no column stands in a row of a page, placed by its wiring (layout-0288).

A box wired by fan trunks alone is a card block with `columns=()` (layout-0283). Stage 3 seats it
immediately after the fan block that most trunks end at it from (ties: natural key of the block
"""

from __future__ import annotations

from dataclasses import replace
from itertools import pairwise
from typing import TYPE_CHECKING

import pytest
from options_fixtures import core_options

from fransys_layout.core import Hints
from fransys_layout.core.cut import cut_pages
from fransys_layout.core.cut_guard import unplaced
from fransys_layout.core.flow_values import BlockList, End
from fransys_layout.core.order_bare import Seating, seat_bare_cards

from .blocks_fixtures import box_sym, natural_ranks, ranked
from .conftest import MARKERS
from .flow_builders import elem, free, net, problem
from .order_fixtures import block, flow
from .pack_fixtures import boxpin_end, column, lane
from .pipeline_fixtures import blocks_of, cut_of, flow_of, ordered_of, placed_of
from .test_box_blocks import chain_shape

if TYPE_CHECKING:
    from fransys_layout.core.flow_values import CutResult
    from fransys_layout.core.values import Net, PlacementProblem, Sym


OPTIONS = core_options(marker_boxes=MARKERS)


def two_fans(ends_a: int, ends_b: int, *, a_first: bool = True) -> PlacementProblem:
    """Box K with trunk ends on fan A (A1, A2) and fan B (B1, B2): ends_a and ends_b pins each.

    a_first False reverses the group order, so the block list stands [B, A] while natural key
    still ranks A first.
    """
    pins = [f"K.p{i}" for i in range(1, ends_a + ends_b + 1)]
    syms = [
        box_sym("K", None, ends_a + ends_b),  # no group: a box-driven fan votes over its legs (R3648)
        *(free(t, group="GA") for t in ("A1", "A2")),
        *(free(t, group="GB") for t in ("B1", "B2")),
    ]
    nets = [
        net("ta", *pins[:ends_a], "A1.e", "A2.e"),
        net("tb", *pins[ends_a:], "B1.e", "B2.e"),
    ]
    hints = Hints(group_order=("GA", "GB") if a_first else ("GB", "GA"))
    return problem(syms, nets, hints)


def _seated(prob: PlacementProblem) -> list[str]:
    """Stage 3's block ids for the problem's one unit, in order."""
    lists = ordered_of(prob, OPTIONS)
    return [b.id for b in lists.blocks]


def _rows(result: CutResult, block: str) -> list[tuple[int, tuple[str, ...]]]:
    """(page, the row's blocks) of every row the block stands in."""
    return [(p.page, r.blocks) for p in result.spec.pages for r in p.rows if block in r.blocks]


@pytest.mark.parametrize(
    ("ends_a", "ends_b", "a_first", "expected"),
    [
        (1, 2, True, ["fan:c:A1", "fan:c:B1", "box:K"]),
        (2, 1, False, ["fan:c:B1", "fan:c:A1", "box:K"]),
        (1, 2, False, ["fan:c:B1", "box:K", "fan:c:A1"]),
        (1, 1, False, ["fan:c:B1", "fan:c:A1", "box:K"]),  # a tie: A ranks first by natural key
    ],
)
def test_a_card_stands_after_the_fan_block_with_most_trunks_ending_at_it(ends_a: int, ends_b: int, *, a_first: bool, expected: list[str]) -> None:
    prob = two_fans(ends_a, ends_b, a_first=a_first)
    result = cut_of(prob)
    assert result.spec.findings == ()  # BLOCK_NOT_PLACED would name box:K
    assert _seated(prob) == expected
    assert len(_rows(result, "box:K")) == 1
    assert _box_pages(prob, "K") == [1]


@pytest.mark.rule("LONE-STRIP-SEAT")
@pytest.mark.parametrize(
    ("strips", "nets", "boxed", "expected"),
    [
        ("lf", "lg", "", "flg"),  # one card or fan block shares the strip, which beats the net
        ("lfg", "", "", "lfg"),  # two share the strip
        ("", "lg", "", "fgl"),  # no strip is shared: the net
        ("lf", "", "l", "lfg"),  # a column on a box pin is not lone
        ("lf", "", "d", "lfg"),  # a column with a device cell is not lone
        ("", "", "", "lfg"),  # nothing shared
        ("", "lfg", "", "lfg"),  # two share the net
        ("lfg", "lg", "", "fgl"),  # two share the strip: the one that shares the net
        ("lfg", "lfg", "", "lfg"),  # two share the strip and two the net
    ],
)
def test_a_lone_column_stands_after_the_one_block_that_shares_its_strip_or_net(strips: str, nets: str, boxed: str, expected: str) -> None:
    heads = {c: boxpin_end("B", "p") if c in boxed else End("open", net="n" if c in nets else None) for c in "lfg"}
    fl = flow(columns=[column(c, lane(c, *(("d",) if c == "l" and "d" in boxed else ())), head=heads[c]) for c in "lfg"])
    blocks = tuple(replace(block([c], kind="column" if c == "l" else "fan"), id=c) for c in "lfg")
    syms = [elem(c, row_group="X" if c in strips else "Y" if c == "l" else None) for c in "lfg"]
    seated = seat_bare_cards(BlockList(blocks), fl, syms, ("row_group", "net"), Seating(natural_ranks("lfg")))
    assert "".join(b.id for b in seated.blocks) == expected


@pytest.mark.rule("LONE-STRIP-SEAT")
def test_an_order_call_wins_over_the_seat_of_a_lone_column() -> None:
    fl = flow(columns=[column(c, lane(c)) for c in "lfg"])
    blocks = tuple(replace(block([c], kind="column" if c == "l" else "fan"), id=c, group="A" if c == "l" else "B") for c in "lfg")
    syms = [elem(c, row_group="X" if c in "lf" else "Y") for c in "lfg"]
    seated = seat_bare_cards(BlockList(blocks), fl, syms, ("row_group",), Seating(natural_ranks("lfg"), frozenset("AB")))
    assert "".join(b.id for b in seated.blocks) == "lfg"


def test_a_second_seating_that_meets_no_more_pairs_is_dropped() -> None:
    syms = [box_sym("A", "A", 1), box_sym("B", "B", 1), free("C1", group="C"), free("C2", group="C")]
    prob = problem(syms, [net("n", "C1.e", "C2.e")], Hints(order_pairs=(("A", "B"), ("B", "C"))))
    assert _seated(prob)[1:] == ["box:A", "box:B"]  # held, B would stand first: (A, B) broken for (B, C)


def _box_pages(prob: PlacementProblem, box: str) -> list[int]:
    """The page numbers stage 5 places the box on, once each."""
    return [pg.page for pg in placed_of(prob).pages if any(s.sym == box for s in pg.placed)]


def foot_shape() -> PlacementProblem:
    """Box B met only by the foot of a column whose head is on box A: no trunk, no box hop."""
    syms = [box_sym("A", "PLC", 1), box_sym("B", "PLC", 1), elem("E")]
    return problem(syms, [net("n1", "A.p1", "E.n"), net("n2", "E.s", "B.p1")])


def test_a_card_with_no_trunk_and_no_hop_shares_the_last_row() -> None:
    result = cut_of(foot_shape())
    last = result.spec.pages[-1].rows[-1].blocks
    assert last[-1] == "box:B"
    assert len(last) > 1
    assert [f.code for f in result.spec.findings] == []
    assert _box_pages(foot_shape(), "B") == [1]


def test_a_refused_chain_box_is_seated_and_drawn_not_dropped() -> None:
    """R348: a refused chain (pins do not face) degrades to a drawing: every box has a row."""
    result = cut_of(chain_shape())
    placed = {b for p in result.spec.pages for r in p.rows for b in r.blocks}
    assert placed == {f"box:A{i}" for i in (1, 2, 3)}
    assert result.spec.findings == ()
    assert len(result.spec.pages) == 1


def _page_w(prob: PlacementProblem) -> int:
    return prob.area.w - 2 * OPTIONS.margin.w


def test_the_guard_names_a_block_in_no_row() -> None:
    """A lone card left unseated (stage 3 skipped) is BLOCK_NOT_PLACED, naming block and stage."""
    prob = two_fans(1, 2)
    flow = flow_of(prob)
    lists = blocks_of(prob)  # stage 3 not run: the card keeps seat "none"
    found = unplaced(
        lists,
        cut_pages(
            lists,
            flow,
            prob,
            OPTIONS,
        ).spec.pages,
        _page_w(prob),
        OPTIONS,
        {},
    )
    assert [(f.code, f.subject) for f in found] == [("BLOCK_NOT_PLACED", "box:K")]
    assert "stage 4" in found[0].text


def test_the_guard_flags_a_whole_block_in_two_rows() -> None:
    prob = two_fans(1, 2)
    result = cut_of(prob)
    page = result.spec.pages[0]
    twice = replace(page, rows=(*page.rows, page.rows[-1]))
    found = unplaced(result.blocks, (twice,), _page_w(prob), OPTIONS, {})
    assert [(f.code, f.subject) for f in found] == [("BLOCK_NOT_PLACED", "box:K")]


def _star() -> PlacementProblem:
    """Hub H wired to leaves L1 (at H.p2) and L2 (at H.p1): the host's pin order is L2, L1; tag order is L1, L2."""
    boxes = [box_sym("H", "PLC", 2), box_sym("L1", "PLC", 1), box_sym("L2", "PLC", 1)]
    return problem(boxes, [net("n1", "H.p2", "L1.p1"), net("n2", "H.p1", "L2.p1")])


@pytest.mark.rule("BARE-CARD-2")
def test_cards_wired_to_one_bare_card_follow_it_in_its_pin_order() -> None:
    """BARE-CARD-2 (layout-0580): a bare peer hosts; its leaves stand in its pin order, not in tag order."""
    assert _seated(_star()) == ["box:H", "box:L2", "box:L1"]


def _chain(order: str, wires: int = 1, *, group: str = "PLC") -> tuple[list[Sym], list[Net]]:
    """Boxes `order` (space split) wired one to the next, on their right pins out and left pins in."""
    names, n = order.split(), range(1, wires + 1)
    hops = [net(f"{a}{k}", f"{a}.p{wires + k}", f"{b}.p{k}") for a, b in pairwise(names) for k in n]
    return [box_sym(x, group, 2 * wires) for x in names], hops


def _boxes(order: str) -> list[str]:
    return [f"box:{x}" for x in order.split()]


@pytest.mark.rule("BARE-CARD-2")
@pytest.mark.parametrize("order", ["J1 J5 J2 J6 J3 J7 J4 J8", "J8 J7 J6 J5 J4 J3 J2 J1"])
def test_a_chain_of_boxes_stands_in_its_wired_order(order: str) -> None:
    """R7465: tags shuffled or backwards along the chain; the boxes stand as they are wired."""
    syms, nets = _chain(order, 2)
    assert _seated(problem(ranked(syms), nets)) == _boxes(order)


@pytest.mark.parametrize(
    ("asked", "drawn"),
    [("A1 A2 A3 A4", "A1 A2 A3 A4"), ("A4 A2 A3 A1", "A4 A2 A3 A1"), ("A2 A1", "A2 A1 A3 A4")],
)
def test_guard_an_asked_order_drops_the_chain(asked: str, drawn: str) -> None:
    """R7465 addition 1: a guard; the order the engineer asks for wins over the wired order."""
    hints = Hints(order_pairs=tuple(pairwise(asked.split())))
    syms, nets = _chain("A1 A3 A2 A4")
    assert _seated(problem(ranked(syms), nets, hints)) == _boxes(drawn)


def test_guard_a_loose_card_stands_after_an_asked_chain() -> None:
    """R7465 addition 2: a guard; the card in no chain goes to the unit's end."""
    syms, nets = _chain("A1 A3 A2 A4")
    hints = Hints(order_pairs=tuple(pairwise(["A1", "A2", "A3", "A4"])))
    loose = [box_sym("Z", "PLC", 1), *syms]
    assert _seated(problem(ranked(loose), nets, hints)) == _boxes("A1 A2 A3 A4 Z")


def test_an_order_in_one_chain_leaves_the_other_wired() -> None:
    """R7465 addition 1: the drop is per chain."""
    (b, hb), (c, hc) = _chain("B1 B3 B2 B4"), _chain("C1 C3 C2 C4")
    seated = _seated(problem(ranked(b + c), hb + hc, Hints(order_pairs=(("B2", "B1"),))))
    assert seated == _boxes("B2 B1 B3 B4 C1 C3 C2 C4")


def test_guard_a_box_with_columns_splits_the_chain() -> None:
    """R7465 addition 1: two loose boxes each side of X make no chain of four, so tag order holds."""
    syms, nets = _chain("A3 A1 X A4 A2")
    syms[2] = box_sym("X", "PLC", 3)
    nets.append(net("m", "X.p3", "F.n"))
    seated = _seated(problem(ranked([*syms, free("F", group="PLC")]), nets))
    assert [b for b in seated if b != "box:X"] == _boxes("A1 A2 A3 A4")


@pytest.mark.rule("BARE-CARD-2")
def test_a_card_in_a_chain_keeps_the_tag_order() -> None:
    """R2099: a chain end whose peer has a second peer that is not a leaf is not hung on it."""
    boxes = [box_sym(f"A{i}", "PLC", 2) for i in (1, 2, 3, 4)]
    wires = [net("n1", "A1.p1", "A2.p1"), net("n2", "A2.p2", "A3.p1"), net("n3", "A3.p2", "A4.p1")]
    assert _seated(problem(boxes, wires)) == ["box:A1", "box:A2", "box:A3", "box:A4"]


def test_a_lone_pair_is_hosted_by_the_card_with_the_smaller_block_id() -> None:
    boxes = [box_sym("P2", "PLC", 1), box_sym("P1", "PLC", 1)]
    assert _seated(problem(boxes, [net("n1", "P1.p1", "P2.p1")])) == ["box:P1", "box:P2"]
