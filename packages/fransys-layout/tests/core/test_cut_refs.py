"""Stage 4's references and findings on hand-built problems: copies, P3, stubs, tall, spilled.

A page holds 1280 x 822 G inside the 16 G margins. Sizes are in G; the designation label is
Size(16, 8) everywhere (cut_fixtures).
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import replace
from itertools import accumulate, combinations, permutations, product
from types import SimpleNamespace
from typing import Any

import pytest
from hypothesis import assume, given, settings
from hypothesis import strategies as st
from options_fixtures import core_options

from fransys_layout.core import (
    Bundle,
    Facts,
    Net,
    PinRef,
    PlacementProblem,
    Size,
    Unit,
    build_flow,
    order_blocks,
    stub_bundles,
)
from fransys_layout.core.blocks import assign_blocks
from fransys_layout.core.cut import cut_pages
from fransys_layout.core.cut_account_check import carriers
from fransys_layout.core.cut_ends import lane_ends
from fransys_layout.core.cut_ledger import _merged, _pole_carried, account
from fransys_layout.core.cut_loss import arrowed, restood, whole, withdrawn
from fransys_layout.core.cut_pieces import fan_pins
from fransys_layout.core.cut_refs import _column_pin, across, star_of, with_copies
from fransys_layout.core.errors import CoreError
from fransys_layout.core.fallback import fallback
from fransys_layout.core.flow_values import Attach, CrossLink, CutResult, Fan, FlowGraph
from fransys_layout.core.geometry import marker_box_at
from fransys_layout.core.outputs import Refused, Trunk
from fransys_layout.core.text_ends import MarkEnv, pinned_stand
from fransys_layout.core.values import CutEnd, PagePlan, Ref, RefEnd, RefKind, RowPlan, StandClass
from fransys_model.kernel import UnionFind

from .conftest import MARKERS
from .cut_fixtures import AREA, box_sym, chain, cut_of, elem, free, net, page_of, refs_of, side
from .flow_builders import conductors, hub_pins

# copies and the P3 check

FEED = net("feed", *hub_pins("t0"), "k1.n", "k2.n", "k3.n")
HUB_FACTS = Facts(far_ends=tuple((PinRef("t0", "n"), p) for p in FEED.pins[2:]))  # a star: the hub t0 has a conductor to each leg


def test_a_free_sided_hub_is_copied_onto_the_other_page_of_its_fan() -> None:
    """The hub t0 heads leg k1; legs k2 and k3 stand on page 2: page 2 draws t0 again, no arrow."""
    syms = [free("t0"), elem("k1", 700, 400), elem("k2", 600, 400), elem("k3", 600, 400)]
    result = cut_of(syms, [FEED], HUB_FACTS)
    assert page_of(result) == {"c:k1": 1, "c:k2": 2, "c:k3": 2}
    assert [(p.page, [r.columns for r in p.rows]) for p in result.spec.pages] == [
        (1, [("c:k1",)]),
        (2, [("c:k2", "c:k3")]),
    ]
    assert result.spec.reference_plan == (Ref("feed", RefKind.COPY, (RefEnd(2, "c:k1", PinRef("k2", "n")),), 0),)
    (finding,) = result.spec.findings
    assert (finding.code, finding.page, finding.subject) == (
        "HEAD_OFF_LEGS",
        1,
        "f:feed",
    )  # one leg with the head, two on page 2
    assert finding.text.startswith("f:feed")


def no_pin_holds_two_ends_of_one_net(refs: tuple[Ref, ...] | list[Ref]) -> bool:
    """PAGE-CUT: one conductor is carried once, so no pin is the end of two references of one net."""
    ends = [(r.net, e.pin) for r in refs for e in r.ends if e.pin is not None]
    return len(ends) == len(set(ends))


@pytest.mark.rule("PAGE-CUT")
def test_a_tag_pair_that_a_copy_of_its_net_ends_at_one_of_its_pins_is_not_planned() -> None:
    """KI-1260: a fold tag, a cut tag and the terminal copy each carried one conductor; the copy alone does."""
    ends = (RefEnd(1, "c:a", PinRef("f", "in")), RefEnd(2, "c:b", PinRef("t", "n")))
    tag, other = Ref("feed", RefKind.TAG, ends, 3), Ref("other", RefKind.TAG, ends, 3)
    copy = Ref("feed", RefKind.COPY, (RefEnd(1, "c:a", PinRef("f", "in")),), 0)
    assert not no_pin_holds_two_ends_of_one_net([tag, copy])
    planned = with_copies([tag, tag, other], [copy])
    assert planned == [other, copy]
    assert no_pin_holds_two_ends_of_one_net(planned)


def _tag(*pins: PinRef, ref_id: int = 0) -> Ref:
    """A tag ref of net n with one end on page 1 at each of `pins`."""
    return Ref("n", RefKind.TAG, tuple(RefEnd(1, None, p) for p in pins), ref_id)


def _pins(names: str) -> list[PinRef]:
    return [PinRef(s, "e") for s in names]


@pytest.mark.parametrize(
    ("pairs", "stars"),
    [
        ([], []),
        (["ab"], ["ab"]),
        (["ab", "bc"], ["abc"]),  # a chain
        (["ab", "cd"], ["ab", "cd"]),  # disjoint
        (["ab", "cd", "bc"], ["abcd"]),  # a pair that joins two stars
        (["abc", "ab", "cd"], ["abcd"]),  # a star, a pair inside it, a pair reaching out
        (["ab", "ba"], ["ab"]),  # the same pins twice
    ],
)
def test_star_of_is_the_set_of_pins_a_chain_of_pairs_links(pairs: list[str], stars: list[str]) -> None:
    """MARKER-ONE-PER-PIN R4695: each pin the pairs end maps to its connected component, and nothing else is mapped."""
    got = star_of(_tag(*_pins(p)) for p in pairs)
    assert {frozenset(v) for v in got.values()} == {frozenset(("n", PinRef(s, "e")) for s in star) for star in stars}
    assert all(k in v for k, v in got.items())
    assert set(got) == {("n", PinRef(s, "e")) for p in pairs for s in p}


def test_star_of_keeps_the_nets_apart_and_skips_a_pinless_end() -> None:
    """The same pins on two nets are two stars; an end with no pin joins nothing."""
    a, b = _pins("ab")
    other = Ref("m", RefKind.TAG, (RefEnd(1, None, a), RefEnd(1, None, b)), 0)
    pinless = Ref("n", RefKind.TAG, (RefEnd(1, None, a), RefEnd(1, None, None)), 0)
    got = star_of([_tag(a, b), other, pinless])
    assert got[("n", a)] == frozenset({("n", a), ("n", b)})
    assert got[("m", a)] == frozenset({("m", a), ("m", b)})


@pytest.mark.rule("PAGE-CUT")
def test_tag_refs_of_one_net_that_share_a_pin_join_into_the_first_and_the_reader_still_finds_every_partner() -> None:
    """R4677, R4711: a cut pair inside the handed star goes; a pair reaching out and a pair that joins two stars join it.
    `carriers` (the reader's join) carries every directed end as before."""
    a, b, c, d = _pins("abcd")
    star, cut_pair, reaching = _tag(a, b, c), _tag(a, b, ref_id=3), _tag(a, d, ref_id=3)
    planned = with_copies([cut_pair, reaching, star], [])
    assert planned == [_tag(a, b, d, c, ref_id=3)]
    ends = [*permutations((a, b, c), 2), (a, d), (d, a)]
    pieces = [[p] for p in (a, b, c, d)]
    kept = carriers(ends, pieces, planned, ((), (), {}))
    full = carriers(ends, pieces, [cut_pair, reaching, star], ((), (), {}))
    assert kept == full


@pytest.mark.rule("PAGE-CUT")
def test_two_stars_a_pair_joins_become_one_and_disjoint_stars_and_other_nets_stay() -> None:
    """R4695: stars a-b and c-d on one net; the cut pair b-c joins them. The star e-f shares no pin and stays."""
    a, b, c, d, e, f = _pins("abcdef")
    other_net = Ref("m", RefKind.TAG, tuple(RefEnd(1, None, p) for p in (a, b)), 0)
    refs = [_tag(a, b), _tag(c, d), _tag(e, f), other_net, _tag(b, c, ref_id=3)]
    assert with_copies(refs, []) == [_tag(a, b, c, d), _tag(e, f), other_net]


@pytest.mark.rule("PAGE-CUT")
def test_the_three_tags_at_one_pin_of_bank_80_are_one_star_with_one_end_at_that_pin() -> None:
    """R4711 witness: K73-K25 (cut 21), K25-K41 (cut 42) and the star K25-K9-A1 share K25.out; one ref ends it once."""
    k73, k25, k41, k9, a1 = (PinRef(s, "e") for s in ("K73", "K25", "K41", "K9", "A1"))
    star = Ref("n", RefKind.TAG, (RefEnd(1, "c:k25", k25), RefEnd(1, "c:k9", k9), RefEnd(1, "c:a1", a1)), 0)  # the column an end names differs
    refs = [_tag(k73, k25, ref_id=21), _tag(k25, k41, ref_id=42), star]
    (joined,) = with_copies(refs, [])
    assert [e.pin for e in joined.ends] == [k73, k25, k41, k9, a1]
    assert no_pin_holds_two_ends_of_one_net([joined])


@pytest.mark.rule("PAGE-CUT")
def test_no_star_holds_two_pins_of_one_drawn_piece_a_star_joins_by_pin_and_never_through_a_piece() -> None:
    """R4711 P4: K41 has pins a and b on one net, one tag each (K25-K41.a, K41.b-K57). They share no pin: two stars, each holding one K41 pin.
    A tag chain through one pin (K25-K41.a, K41.a-K57) is one star holding K41.a once."""
    k25, k41a, k41b, k57 = PinRef("K25", "o"), PinRef("K41", "a"), PinRef("K41", "b"), PinRef("K57", "i")
    apart = with_copies([_tag(k25, k41a), _tag(k41b, k57)], [])
    assert apart == [_tag(k25, k41a), _tag(k41b, k57)]
    for star in apart:
        pieces = [e.pin.sym for e in star.ends if e.pin is not None]
        assert len(pieces) == len(set(pieces))
    (chain,) = with_copies([_tag(k25, k41a), _tag(k41a, k57)], [])
    assert [e.pin for e in chain.ends] == [k25, k41a, k57]


def test_a_copy_has_one_end_for_each_page_beyond_the_hubs_own() -> None:
    """Three legs of 700 G each take a page; the hub is copied onto pages 2 and 3, P3 is silent."""
    syms = [free("t0"), *(elem(f"k{i}", 700, 400) for i in (1, 2, 3))]
    result = cut_of(syms, [FEED], HUB_FACTS)
    assert page_of(result) == {"c:k1": 1, "c:k2": 2, "c:k3": 3}
    assert result.spec.reference_plan == (
        Ref(
            "feed",
            RefKind.COPY,
            (RefEnd(2, "c:k1", PinRef("k2", "n"), stand=StandClass.TRUNK_END), RefEnd(3, "c:k1", PinRef("k3", "n"), stand=StandClass.TRUNK_END)),
            0,
        ),
    )
    assert result.spec.findings == ()  # every page holds one leg: the head's page holds no fewer


def test_the_p3_check_is_silent_when_the_head_page_holds_the_most_legs() -> None:
    syms = [free("t0"), elem("k1", 500, 400), elem("k2", 500, 400), elem("k3", 900, 400)]
    result = cut_of(syms, [FEED], HUB_FACTS)
    assert page_of(result) == {"c:k1": 1, "c:k2": 1, "c:k3": 2}
    assert [r.kind for r in result.spec.reference_plan] == ["copy"]
    assert result.spec.findings == ()


@pytest.mark.rule("G09-PAGE")
@pytest.mark.parametrize("code", [pytest.param("HEAD_OFF_LEGS", marks=pytest.mark.rule("FAN-HEAD-WITH-LEGS"), id="FAN-HEAD-WITH-LEGS")])
def test_a_fan_headed_by_a_driver_keeps_its_arrow_and_gets_the_finding(code: str) -> None:
    """No hub on the trunk: nothing to copy, the page cut stays an arrow pair, P3 still reports."""
    syms = [elem("d0", 500, 400), elem("k1", 700, 400), elem("k2", 600, 400), elem("k3", 600, 400)]
    result = cut_of(syms, [net("feed", "d0.s", "k1.n", "k2.n", "k3.n")])
    assert page_of(result) == {"c:d0": 1, "c:k1": 1, "c:k2": 2, "c:k3": 2}
    assert result.spec.reference_plan == (
        Ref(
            "f:feed",
            RefKind.ARROW,
            (RefEnd(1, "c:k1", PinRef("k1", "n"), 0), RefEnd(2, "c:k2", PinRef("k2", "n"), 0)),
            0,
        ),
    )
    assert [(f.code, f.page, f.subject) for f in result.spec.findings] == [(code, 1, "f:feed")]


@pytest.mark.rule("PAGE-CUT")
@pytest.mark.parametrize("head", ["driver", "hub"])
@pytest.mark.parametrize("legs", [2, 3, 4])
@pytest.mark.parametrize("width", [700, 800])
def test_every_trunk_that_crosses_a_page_cut_has_an_end_of_a_reference_on_each_page_it_has_pins(head: str, legs: int, width: int) -> None:
    """Class: a trunk's pins on pages p and p+1 are joined by an arrow or copy with an end on each page."""
    first = [elem("d0", 500, 400)] if head == "driver" else [free("t0")]
    pin = "d0.s" if head == "driver" else "t0.e"
    syms = [*first, *(elem(f"k{i}", width, 400) for i in range(legs))]
    result = cut_of(syms, [net("feed", pin, *(f"k{i}.n" for i in range(legs)))])
    pages = sorted(set(page_of(result).values()))
    assert len(pages) > 1
    ended = {e.page for r in result.spec.reference_plan if r.kind in (RefKind.ARROW, RefKind.COPY) for e in r.ends}
    assert set(pages[1:]) <= ended
    assert head == "hub" or pages[0] in ended


def test_a_row_wrap_inside_one_page_plans_no_copy_and_no_finding() -> None:
    """Twelve 150 G legs wrap to a second row of one page: the arrow pair stays, no page crossed."""
    legs = [f"l{i:02d}" for i in range(12)]
    result = cut_of(
        [free("t0"), *(elem(leg, 150) for leg in legs)],
        [net("bus", "t0.e", *(f"{leg}.n" for leg in legs))],
    )
    (page,) = result.spec.pages
    assert len(page.rows) == 2
    assert [r.kind for r in result.spec.reference_plan] == ["arrow"]
    assert result.spec.findings == ()


def hub_case(widths: tuple[int, int, int], heights: tuple[int, int, int]) -> CutResult:
    """Trunk u (a free-sided hub j) joins k1, k2; trunk v (a free-sided hub t) joins k2, k3."""
    cols = [elem(f"k{i}", w, h) for i, (w, h) in enumerate(zip(widths, heights, strict=True), 1)]
    nets = [net("u", *hub_pins("j"), "k1.s", "k2.s"), net("v", *hub_pins("t"), "k2.n", "k3.n")]
    return cut_of([*cols, free("j"), free("t")], nets, Facts(far_ends=conductors(nets)))


def test_a_row_wrap_through_the_trunk_of_a_free_sided_hub_is_not_priced_as_a_copy() -> None:
    """Short columns wrap inside one page through v, which keeps its arrow pair and gets no copy."""
    spec = hub_case((600, 600, 600), (100, 210, 40)).spec
    (page,) = spec.pages
    assert [row.columns for row in page.rows] == [("c:k1", "c:k2"), ("c:k3",)]
    assert [(r.net, r.kind) for r in spec.reference_plan] == [("f:v", "arrow")]


# stubs

NO_FLOW = FlowGraph((), (), (), (), ())


def test_an_end_that_carries_an_arrow_gets_no_stub() -> None:
    """The same net, cut by the DP: every end already stands under an arrow, so none stubs too."""
    syms = [side(n, 700, 500) for n in "xyz"]
    facts = Facts(
        units=(Unit("U1", None, (PinRef("x", "e"),)), Unit("U2", None, (PinRef("z", "e"),))),
        far_ends=(),
    )
    result = cut_of(syms, [net("m", "x.e", "y.e", "z.e", crosses_unit=True)], facts)
    assert refs_of(result, "stub") == []
    arrows = refs_of(result, "arrow")
    assert {e.pin for r in arrows for e in r.ends} >= {PinRef("x", "e"), PinRef("z", "e")}


def test_the_pin_ends_of_one_nets_stubs_stand_in_one_stub_and_the_stubs_of_two_nets_stay_two() -> None:
    a, b, c = _pins("abc")

    def stub(net_id: str, p: PinRef) -> Ref:
        return Ref(net_id, RefKind.STUB, (RefEnd(1, None, p),), 0)

    assert _merged([stub("n", a), stub("n", b), stub("m", c)]) == [Ref("n", RefKind.STUB, (RefEnd(1, None, a), RefEnd(1, None, b)), 0), stub("m", c)]


@pytest.mark.rule("G09-PAGE")
@pytest.mark.parametrize(
    "case",
    [
        pytest.param(
            test_the_pin_ends_of_one_nets_stubs_stand_in_one_stub_and_the_stubs_of_two_nets_stay_two,
            marks=pytest.mark.rule("STUB-STAND"),
            id="STUB-STAND",
        ),
        pytest.param(
            test_two_stars_a_pair_joins_become_one_and_disjoint_stars_and_other_nets_stay, marks=pytest.mark.rule("TAG-STAND"), id="TAG-STAND"
        ),
    ],
)
def test_stub_and_tag_stand(case) -> None:
    """Class test of STUB-STAND and TAG-STAND: one stub a net at its pin ends; one tag a star."""
    case()


def test_a_copied_hub_end_on_a_page_cut_keeps_one_stub_per_pin_for_its_conductors_out_of_the_set() -> None:
    """The copy of t0 on page 2 names k2.n, wired out: the copy carries the net, the stub still names k2.n's conductor (KI1069-B)."""
    syms = [free("t0"), elem("k1", 700, 400), elem("k2", 600, 400), elem("k3", 600, 400)]
    out = tuple((PinRef(k, "n"), PinRef("out", k)) for k in ("k2", "k3"))
    facts = _wired(*out, units=(Unit("U1", None, tuple(a for a, _ in out)),))
    facts = replace(
        facts, far_ends=(*facts.far_ends, (PinRef("t0", "n"), PinRef("k1", "n")), (PinRef("t0", "n"), PinRef("k2", "n")))
    )  # the hub's own conductors
    result = cut_of(syms, [net("feed", *hub_pins("t0"), "k1.n", "k2.n", "k3.n", crosses_unit=True)], facts)
    (copy,) = refs_of(result, "copy")
    assert copy.ends == (RefEnd(2, "c:k1", PinRef("k2", "n")),)
    assert [(e.pin, e.also) for r in refs_of(result, "stub") for e in r.ends] == [(PinRef("k2", "n"), ()), (PinRef("k3", "n"), ())]  # a leg each


def test_a_hub_with_boundary_pins_on_both_sides_is_cut_by_an_arrow_pair_not_copied() -> None:
    """R455: the copy of a unit's boundary terminal tells a reader nothing the arrow pair does."""
    syms = [free("t0"), elem("k1", 700, 400), elem("k2", 600, 400), elem("k3", 600, 400)]
    facts = replace(HUB_FACTS, units=(Unit("U1", None, (PinRef("t0", "n"), PinRef("t0", "s"))),))
    result = cut_of(syms, [FEED], facts)
    assert page_of(result) == {"c:k1": 1, "c:k2": 2, "c:k3": 2}
    assert refs_of(result, "copy") == []
    assert {r.net for r in refs_of(result, "arrow")} == {"f:feed"}


# tall columns


def test_a_tall_column_is_cut_into_two_columns_with_one_planned_tag() -> None:
    """Twelve cells of 96 G stack to 1240 G on an 822 G page; the fold falls after cell 7."""
    ids = [f"k{i:02d}" for i in range(12)]
    result = cut_of([elem(i, 40, 96) for i in ids], chain(ids))
    top, bottom = result.flow.columns
    assert (top.id, bottom.id) == ("c:k00#a", "c:k00#b")
    assert ([c.sym for c in top.lanes[0].cells], [c.sym for c in bottom.lanes[0].cells]) == (
        ids[:7],
        ids[7:],
    )
    assert (top.height, bottom.height) == (
        7 * 96 + 6 * 8,
        5 * 96 + 4 * 8,
    )  # each half its own height: cells and 8 G wires
    assert (top.width, bottom.width) == (40, 40)
    assert result.blocks.blocks[0].columns == ("c:k00#a", "c:k00#b")
    assert result.spec.reference_plan == (
        Ref(
            "x6",
            RefKind.TAG,
            (RefEnd(1, "c:k00#a", PinRef("k06", "s")), RefEnd(1, "c:k00#b", PinRef("k07", "n"))),
            0,
        ),
    )
    (page,) = result.spec.pages
    assert [row.columns for row in page.rows] == [("c:k00#a", "c:k00#b")]


def test_thirty_cells_of_96_g_cut_without_error_into_two_columns() -> None:
    """Thirty cells 96 G wide and 32 G high stack to 1192 G: the tag at the cut holds 48 G, so eighteen fill the page and twelve remain."""
    ids = [f"k{i:02d}" for i in range(30)]
    result = cut_of([elem(i, 96) for i in ids], chain(ids))
    top, bottom = result.flow.columns
    assert [len(c.lanes[0].cells) for c in (top, bottom)] == [18, 12]
    assert (top.height, bottom.height) == (18 * 32 + 17 * 8, 12 * 32 + 11 * 8)
    assert (top.width, bottom.width) == (96, 96)
    assert result.spec.reference_plan == (
        Ref(
            "x17",
            RefKind.TAG,
            (RefEnd(1, "c:k00#a", PinRef("k17", "s")), RefEnd(1, "c:k00#b", PinRef("k18", "n"))),
            0,
        ),
    )


def test_the_split_keeps_every_field_of_the_fan_and_block_it_rewrites() -> None:
    """The tail fan hangs from the foot of the tall column: it moves to the lower half."""
    ids = [f"k{i:02d}" for i in range(12)]
    syms = [*(elem(i, 40, 96) for i in ids), elem("w"), elem("y")]
    prob = PlacementProblem(
        AREA,
        tuple(syms),
        (*chain(ids), net("tail", "k11.s", "w.n", "y.n")),
        facts=Facts(far_ends=()),
    )
    options = core_options(
        marker_boxes=MARKERS,
    )
    flow = build_flow(prob, options)
    (_tail,) = flow.fans
    lists = order_blocks(assign_blocks(flow, prob, options), flow, options, prob.symbols, ("row_group", "net"))
    lists = replace(lists, blocks=tuple(replace(b, fixed_order=True) for b in lists.blocks))
    result = cut_pages(lists, flow, prob, options)
    (moved,) = result.flow.fans
    assert (moved.drivers[0].column, moved.drivers[0].cell) == ("c:k00#b", 11 - 7)
    before = next(b for b in lists.blocks if "c:k00" in b.columns)
    after = next(b for b in result.blocks.blocks if "c:k00#a" in b.columns)
    assert after.fixed_order
    assert after.height_est < before.height_est  # the block is as tall as its pieces
    assert replace(after, columns=before.columns, height_est=before.height_est) == before


# columns spilled off an overfull card


def overfull(height: int) -> CutResult:
    """Box A1 with forty columns of 64 G, one on each pin.

    More columns than the 1280 G page holds at their pitch: the blocks stage keeps what fits
    on the card and lets the rest leave it and stand free.
    """
    syms = [box_sym(40, 20), *(elem(f"k{i}", 64, height, "CH") for i in range(1, 41))]
    return cut_of(syms, [net(f"n{i}", f"A1.p{i}", f"k{i}.n") for i in range(1, 41)])


def spilled_of(result: CutResult) -> tuple[list[str], list[str]]:
    """The columns of the card of A1 and the columns that left it, as the blocks stage made them."""
    unit = result.blocks
    card = [c for b in unit.blocks if b.kind == "box" for c in b.columns]
    return card, [c for b in unit.blocks if b.kind == "column" for c in b.columns]


def test_each_spilled_column_gets_one_tag_to_its_box_pin() -> None:
    result = overfull(32)
    card, spilled = spilled_of(result)
    assert spilled
    first, second = result.spec.pages  # PAGE-CUT: the overfull card is cut, the spill is page 2
    assert any(set(card) <= set(row.columns) for row in first.rows)  # the card is never cut
    assert {c for row in second.rows for c in row.columns} == set(spilled)
    expected = [
        Ref(
            f"n{c[3:]}",
            RefKind.TAG,
            (RefEnd(2, c, PinRef(f"k{c[3:]}", "n")), RefEnd(1, None, PinRef("A1", f"p{c[3:]}"))),
            i,
        )
        for i, c in enumerate(spilled)
    ]
    assert list(result.spec.reference_plan) == expected  # the columns of the card plan nothing


def test_a_spilled_tag_end_carries_the_page_of_its_own_side() -> None:
    """Columns 320 G tall fill the card's page: the free columns take page 2, the box pin stays."""
    result = overfull(320)
    card, spilled = spilled_of(result)
    where = page_of(result)
    assert {where[c] for c in card} == {1}
    assert {where[c] for c in spilled} == {2}
    tags = result.spec.reference_plan
    assert [t.net for t in tags] == [f"n{c[3:]}" for c in spilled]
    assert {(t.ends[0].page, t.ends[1].page) for t in tags} == {(2, 1)}


def test_a_spilled_column_holding_no_pin_of_the_net_raises_naming_the_net_column_and_fix() -> None:
    """Column k1-k2 holds no pin of net m (on k3 and k4): the spilled tag is refused."""
    syms = [elem("k1"), elem("k2"), elem("k3"), elem("k4")]
    result = cut_of(syms, [*chain(["k1", "k2"]), net("m", "k3.n", "k4.n")])
    (column,) = [c for c in result.flow.columns if any(x.sym == "k1" for ln in c.lanes for x in ln.cells)]
    with pytest.raises(
        CoreError,
        match=(
            r"cut: net m: spilled column c:k1 holds none of its pins; "
            r"a spilled tag is planned only for a column that holds a pin of the net"
        ),
    ):
        _column_pin(column, net("m", "k3.n", "k4.n"), {})


@pytest.mark.parametrize(("rank_k1", "rank_k2", "named"), [(0, 1, "k1"), (1, 0, "k2")])
def test_a_spilled_columns_pin_is_the_one_of_the_lowest_symbol_rank_not_id_text(rank_k1: int, rank_k2: int, named: str) -> None:
    """KI-572 (RANK-INVARIANCE R3): the same ids with swapped ranks name the other pin."""
    from fransys_layout.core.order import pin_keys

    result = cut_of([elem("k1"), elem("k2")], chain(["k1", "k2"]))
    (column,) = result.flow.columns
    m = net("m", "k2.n", "k1.n")
    problem = SimpleNamespace(symbols=[SimpleNamespace(id="k1", rank=rank_k1), SimpleNamespace(id="k2", rank=rank_k2)], nets=[m])
    assert _column_pin(column, m, pin_keys(problem)).sym == named  # ty: ignore[invalid-argument-type]  # SimpleNamespace stands for PlacementProblem


# the ledger: one carrier per required conductor (CUT-LEDGER CL1)


def _wired(*pairs: tuple[PinRef, PinRef], units: tuple[Unit, ...] = ()) -> Facts:
    """Facts whose required conductors are `pairs`, each known from both ends."""
    return Facts(units=units, far_ends=(*pairs, *((b, a) for a, b in pairs)), groups=tuple(pairs))


def _account(syms, nets, facts, planned=()):
    """`account` on the pages the cut gave, with `planned` as the arrows, tags and copies already made."""
    result = cut_of(syms, nets, facts)
    where = {c[2:]: p for c, p in page_of(result).items()}
    return account(PlacementProblem(AREA, tuple(syms), tuple(nets), facts), NO_FLOW, where, planned, result.spec.pages)


def _pair(size: int):
    """Units' boundary pins x.e and y.e, one conductor between them: one page when small, two when big."""
    syms = [side(n, size, size) for n in "xy"]
    x, y = PinRef("x", "e"), PinRef("y", "e")
    return syms, [net("m", "x.e", "y.e", crosses_unit=True)], _wired((x, y)), (x, y)


def test_a_conductor_wired_on_its_page_is_ink_and_gets_no_stub() -> None:
    syms, nets, facts, (x, y) = _pair(200)
    got = _account(syms, nets, facts)
    assert got.refs == ()
    assert got.ink == {(x, y), (y, x)}


def test_a_conductor_across_pages_has_a_stub_at_each_end() -> None:
    syms, nets, facts, (x, y) = _pair(700)
    got = _account(syms, nets, facts)
    assert got.ink == frozenset()
    assert {e.pin for r in got.refs for e in r.ends} == {x, y}


def test_a_conductor_to_a_pin_outside_the_problem_has_a_stub_at_its_near_pin() -> None:
    syms = [side("x", 300, 300), side("y", 300, 300)]
    x = PinRef("x", "e")
    got = _account(syms, [net("m", "x.e", "y.e")], _wired((x, PinRef("out", "e"))))
    assert got.refs == (Ref("m", RefKind.STUB, (RefEnd(1, None, x, far=(PinRef("out", "e"),)),), 0),)
    assert got.carried == {x}


def test_a_crossing_end_stands_at_a_trunk_end_by_its_fans_attachments_on_the_page_not_by_the_nets_pins() -> None:
    """KI-616: x and y attach one fan; z is a net pin of no fan, so its end stands at its pin."""
    syms = [side(n, 200, 200) for n in "xyz"]
    x, y, z = (PinRef(n, "e") for n in "xyz")
    outs = [PinRef(f"out{n}", "e") for n in "xyz"]
    fan = Fan("f", ("m",), (Attach(None, 0, 0, x, net="m"),), (Attach(None, 0, 0, y, net="m"),), None, 1, "S")
    problem = PlacementProblem(AREA, tuple(syms), (net("m", "x.e", "y.e", "z.e", crosses_unit=True),), _wired(*zip((x, y, z), outs, strict=True)))
    got = account(problem, replace(NO_FLOW, fans=(fan,)), dict.fromkeys("xyz", 1), (), ())
    assert {e.pin: e.stand for r in got.refs for e in r.ends} == {x: StandClass.TRUNK_END, y: StandClass.TRUNK_END, z: StandClass.PIN}


def test_a_pin_with_a_drawn_wire_and_a_conductor_out_of_the_problem_has_a_stub_for_the_outer_one() -> None:
    """KI-615: x is ink with y, and wired out of the set: a net crossing a unit still owes x one stub end naming the far pin."""
    syms = [side("x", 300, 300), side("y", 300, 300)]
    x, y, out = PinRef("x", "e"), PinRef("y", "e"), PinRef("out", "e")
    facts = replace(_wired((x, y)), far_ends=(*_wired((x, y)).far_ends, (x, out)))  # the set's groups hold the in-set pair only
    got = _account(syms, [net("m", "x.e", "y.e", crosses_unit=True)], facts)
    assert got.ink == {(x, y), (y, x)}
    assert [(e.pin, e.far) for r in got.refs for e in r.ends] == [(x, (out,))]


def test_a_stub_end_names_the_far_pin_of_every_undrawn_conductor_at_its_pin() -> None:
    """R1581: one stub end per pin, its `far` every far pin of the pin's undrawn conductors, in the order given."""
    syms = [side("x", 300, 300), side("y", 300, 300)]
    x = PinRef("x", "e")
    outs = (PinRef("out", "e"), PinRef("out", "f"))
    got = _account(syms, [net("m", "x.e", "y.e")], _wired((x, outs[0]), (x, outs[1])))
    (ref,) = got.refs
    (end,) = ref.ends
    assert (end.pin, end.far) == (x, outs)


@pytest.mark.parametrize("kind", [RefKind.ARROW, RefKind.COPY])
def test_a_reference_end_at_a_wired_out_pin_still_plans_the_stub_naming_both_far_pins(kind: RefKind) -> None:
    """KI1069-B: a planned arrow or copy at x.e does not hold back the stub for x's conductors out of the set."""
    syms = [side("x", 300, 300), side("y", 300, 300)]
    x = PinRef("x", "e")
    outs = (PinRef("out", "e"), PinRef("out", "f"))
    ref = Ref("m", kind, (RefEnd(1, None, x),), 0)
    got = _account(syms, [net("m", "x.e", "y.e", crosses_unit=True)], _wired((x, outs[0]), (x, outs[1])), (ref,))
    assert [(e.pin, e.far) for r in got.refs if r.kind is RefKind.STUB for e in r.ends] == [(x, outs)]


def test_a_tag_end_at_a_wired_out_pin_names_both_far_pins_and_plans_no_stub() -> None:
    """TAG-NAMES-FAR-END (R5535), amending KI1069-B for tags: the tag at x.e names x's conductors out of the set; no stub stands there."""
    syms = [side("x", 300, 300), side("y", 300, 300)]
    x, y, outs = PinRef("x", "e"), PinRef("y", "e"), (PinRef("out", "e"), PinRef("out", "f"))
    tag = Ref("m", RefKind.TAG, (RefEnd(1, None, x), RefEnd(1, None, y)), 0)
    got = _account(syms, [net("m", "x.e", "y.e", crosses_unit=True)], _wired((x, outs[0]), (x, outs[1])), (tag,))
    assert got.refs == ()
    assert [(e.pin, e.far) for r in got.planned for e in r.ends] == [(x, outs), (y, ())]


def test_an_arrow_end_carries_its_pin_and_the_other_end_stubs() -> None:
    """An arrow on x.e cuts the wire there: x is carried, y on the same page is not drawn to it and stubs."""
    syms, nets, facts, (x, y) = _pair(200)
    arrow = Ref("m", RefKind.ARROW, (RefEnd(1, None, x),), 0)
    got = _account(syms, nets, facts, (arrow,))
    assert got.ink == frozenset()
    assert [e.pin for r in got.refs for e in r.ends] == [y]


def test_an_arrow_with_both_ends_on_one_pin_cuts_it_like_a_lone_end() -> None:
    """CUT-COPY-ENDS: two arrow ends on x.e are one pin, so x.e is cut from y as a lone arrow end cuts it."""
    syms, nets, facts, (x, _y) = _pair(200)
    got = _account(syms, nets, facts, (Ref("m", RefKind.ARROW, (RefEnd(1, None, x), RefEnd(1, None, x)), 0),))
    assert got.ink == frozenset()


def test_a_copy_end_keeps_its_same_page_neighbour_wire() -> None:
    """CUT-COPY-ENDS: a copy stands at x.e and its wire to y on that page is drawn, where an arrow there cuts it."""
    syms, nets, facts, (x, y) = _pair(200)
    got = _account(syms, nets, facts, (Ref("m", RefKind.COPY, (RefEnd(1, None, x),), 0),))
    assert got.ink == {(x, y), (y, x)}


def test_a_cut_end_pin_keeps_its_same_page_neighbour_wire() -> None:
    """R1008: x is tagged to z on another page, so (x, z) is severed; (x, y) on one page stays ink."""
    syms = [side("x", 200, 200), side("y", 200, 200), side("z", 1200, 700)]
    x, y, z = (PinRef(n, "e") for n in "xyz")
    nets = [net("m", "x.e", "y.e", "z.e")]
    tag = Ref("m", RefKind.TAG, (RefEnd(1, None, x), RefEnd(2, None, z)), 0)
    got = _account(syms, nets, _wired((x, y), (x, z)), (tag,))
    assert got.ink == {(x, y), (y, x)}
    assert got.refs == ()


def _line_case(*lines: str):
    """One conductor to outside per symbol x, y, ..., each lone net cut at its pin on the given harness line."""
    syms = [side(n, 100, 100) for n in "xyz"[: len(lines)]]
    nets = [replace(net(f"m{i}", f"{s.id}.e"), cut=(CutEnd(PinRef(s.id, "e"), line),)) for i, (s, line) in enumerate(zip(syms, lines, strict=True))]
    return _account(syms, nets, _wired(*((PinRef(s.id, "e"), PinRef("out", s.id)) for s in syms)))


def test_cut_pins_of_one_line_or_of_no_line_each_end_in_their_own_stub() -> None:
    """R1151: a line pin whose lead stops short is not covered; no pin rides on a neighbour's stub."""
    assert [r.net for r in _line_case("W3/X1", "W3/X1", "W3/X1").refs] == ["m0", "m1", "m2"]
    assert [r.net for r in _line_case("W3/X1", "W4/X1", "").refs] == ["m0", "m1", "m2"]


def test_a_required_pin_that_is_on_no_net_raises_naming_it() -> None:
    syms = [side("x", 100, 100), side("y", 100, 100)]
    with pytest.raises(CoreError, match=r"a pin of a required group has no ink and no reference: x q"):
        _account(syms, [net("m", "y.e")], _wired((PinRef("x", "q"), PinRef("out", "q"))))


def test_every_row_piece_of_a_net_on_one_page_gets_a_stub_naming_a_pin_outside_it() -> None:
    """R676: twelve 150 G legs wrap to two rows; each row is a drawn piece and carries a stub at a pin wired to the other row."""
    legs = [f"l{i:02d}" for i in range(12)]
    syms = [free("t0"), *(elem(leg, 150) for leg in legs)]
    names = [*hub_pins("t0"), *(f"{leg}.n" for leg in legs)]
    pins = [PinRef(*n.split(".")) for n in names]
    facts = Facts(far_ends=tuple(pr for p in pins[1:] for pr in ((pins[0], p), (p, pins[0]))), groups=(tuple(pins),))
    nets = [net("bus", *names)]
    cut = cut_of(syms, nets, facts)
    (page,) = cut.spec.pages
    row_of = {c[2:]: r for r, row in enumerate(page.rows) for c in row.columns}
    got = account(PlacementProblem(AREA, tuple(syms), tuple(nets), facts), cut.flow, dict.fromkeys(row_of, page.page), (), (page,))
    assert {row_of[e.pin.sym] for r in got.refs for e in r.ends if e.pin} == {0, 1}


def _legs_of(far: tuple[tuple[PinRef, PinRef], ...], ink: set[tuple[PinRef, PinRef]], *, fanned: bool = True) -> tuple[list[Ref], list[Ref]]:
    """`_legs` on a fan pin x.e (in no fan when not `fanned`) with a lead stub: `far` its conductors, `ink` the ones drawn."""
    from fransys_layout.core.cut_ledger import _legs

    x = PinRef("x", "e")
    fan = Fan("f", ("m",), (Attach("c:x", 0, 0, x, net="m"),), (), None, 1, "H")
    page = PagePlan(1, (RowPlan(("c:x",), ()),), ())
    problem = PlacementProblem(AREA, (side("x", 40, 40),), (net("m", "x.e", "y.e"),), Facts(far_ends=far))
    made = [Ref("m", RefKind.STUB, (RefEnd(1, None, x),), 0)]
    flow: Any = SimpleNamespace(fans=[fan] if fanned else [], columns=())
    return _legs(problem, flow, {"x": 1, "y": 1, "z": 2, "c:x": 1}, [page], (ink, made, []))


def test_a_pin_drawn_to_every_far_end_plans_no_crossing_stub() -> None:
    """KI-599 (R5626): `_crossing` plans per conductor: a page-alone end stands only at a pin with an undrawn conductor, none at a drawn one."""
    from fransys_layout.core.cut_ledger import _crossing

    x, y = PinRef("x", "e"), PinRef("y", "e")
    problem = PlacementProblem(
        AREA, (side("x", 40, 40), side("y", 40, 40)), (net("m", "x.e", "y.e", crosses_unit=True),), Facts(far_ends=((x, y), (y, x)))
    )
    flow: Any = SimpleNamespace(fans=[])

    def ends(undrawn: set[PinRef]) -> list[PinRef | None]:
        return [e.pin for r in _crossing(problem, flow, {"x": 1, "y": 2}, (set(), set(), undrawn)) for e in r.ends]

    assert ends({x, y}) == [x, y]
    assert ends({y}) == [y]
    assert ends(set()) == []


def test_a_fan_pin_drawn_to_every_far_end_keeps_no_stub_and_no_leg() -> None:
    """MARKER-FREE-SIDE (R1301): a one-sided pin carries no marker; its undrawn conductors get a leg each, a pin with none gets none."""
    x, y, z = PinRef("x", "e"), PinRef("y", "e"), PinRef("z", "e")
    assert _legs_of(((x, y),), {(x, y)})[1] == []
    kept, legs = _legs_of(((x, y), (x, z)), {(x, y)})
    assert kept == []
    assert [r.ends[0].pin for r in legs] == [x]
    kept, legs = _legs_of(((x, z),), set())
    assert kept == []
    assert [r.ends[0].pin for r in legs] == [x]
    assert _legs_of((), set())[1] == []  # a pin with no conductor gets no leg (R1308, R1541)
    kept, legs = _legs_of(((x, y), (x, z)), {(x, y)}, fanned=False)  # el-0108: in no fan it has no leg, so its stub stays
    assert [e.pin for r in kept for e in r.ends] == [x]
    assert legs == []


def test_a_pin_is_carried_only_when_every_conductor_leaves_by_a_stub_at_it() -> None:
    """G06-WIRES: a stub at the pin carries it; a pair of ink at the pin, or a copy standing there, does not."""
    from fransys_layout.core.cut_drawn import carried_pins

    x, y = PinRef("x", "e"), PinRef("y", "e")
    stub, copy = (Ref("m", kind, (RefEnd(1, None, x),), 0) for kind in (RefKind.STUB, RefKind.COPY))
    assert [carried_pins([stub], set()), carried_pins([stub], {(x, y)}), carried_pins([copy], set())] == [{x}, set(), set()]


def test_a_mated_pin_is_never_carried_so_the_router_taps_it() -> None:
    """R6772: a stub that names a mate carries no wire."""
    from fransys_layout.core.cut_drawn import carried_pins

    x, y = PinRef("x", "e"), PinRef("y", "e")
    stubs = [Ref("m", RefKind.STUB, (RefEnd(1, None, pin),), 0) for pin in (x, y)]
    assert carried_pins(stubs, set(), {x}) == {y}


def _lane_legs(poles: int, far: str, *, arrow: bool) -> list[Ref]:
    """`_legs` on `poles` driver pins x.e* with conductors to y.e* on page 2; `far`: y is on x's fan, on another fan or on none."""
    from fransys_layout.core.cut_ledger import _legs

    xs, ys = ([PinRef(s, f"e{i}") for i in range(poles)] for s in "xy")
    on_x, on_y = (tuple(Attach(f"c:{p[0].sym}", i, 0, q, net=f"n{i}") for i, q in enumerate(p)) for p in (xs, ys))
    fans = [Fan("f", tuple(f"n{i}" for i in range(poles)), on_x, on_y if far == "same" else (), None, poles, "H")]
    fans += [Fan("g", fans[0].nets, on_y, (), None, poles, "H")] if far == "other" else []
    pages = [PagePlan(1, (RowPlan(("c:x",), ()),), ()), PagePlan(2, (RowPlan(("c:y",), ()),), ())]
    nets = tuple(net(f"n{i}", f"x.e{i}", f"y.e{i}") for i in range(poles))
    problem = PlacementProblem(AREA, (side("x", 40, 40), side("y", 40, 40)), nets, Facts(far_ends=tuple(zip(xs, ys, strict=True))))
    made = [Ref(f"n{i}", RefKind.STUB, (RefEnd(1, None, p),), 0) for i, p in enumerate(xs)]
    arrows = [Ref(f"n{i}", RefKind.ARROW, (RefEnd(1, None, a), RefEnd(2, None, b)), 0) for i, (a, b) in enumerate(zip(xs, ys, strict=True))]
    flow: Any = SimpleNamespace(fans=fans, columns=())
    return _legs(problem, flow, {"x": 1, "y": 2, "c:x": 1, "c:y": 2}, pages, (set(), made, arrows if arrow else []))[1]


@pytest.mark.parametrize("poles", [1, 2, 3])
@pytest.mark.parametrize(("far", "arrow", "leg"), [("same", True, False), ("same", False, True), ("other", True, True), ("none", True, True)])
def test_a_pin_gets_a_leg_only_when_a_conductor_leaves_its_lane_or_no_pair_joins(poles: int, far: str, *, arrow: bool, leg: bool) -> None:
    """CUT-CONTINUATION C2, C3 (R3564): a far pin on the pin's fan, joined by a pair, is drawn and needs no leg; any other keeps its leg."""
    assert bool(_lane_legs(poles, far, arrow=arrow)) is leg


def test_a_tagged_link_gets_its_tag_and_with_copies_joins_it_with_the_planned_refs_that_share_a_pin() -> None:
    """layout-0508, layout-0666: a handed link is planned a tag pair even when the cut planned its pins; the join makes one star."""
    a, b = PinRef("a", "p"), PinRef("b", "p")
    flow: Any = SimpleNamespace(columns=(), cross_links=[CrossLink("n", tuple(Attach(None, 0, 0, p, net="n") for p in (a, b)), tagged=True)])
    got = across(flow, {"a": 1, "b": 1})
    assert [(r.net, r.kind, [e.pin for e in r.ends]) for r in got] == [("n", RefKind.TAG, [a, b])]
    assert with_copies([Ref("n", RefKind.TAG, (RefEnd(1, None, a), RefEnd(1, None, b)), 3), *got], []) == [
        Ref("n", RefKind.TAG, (RefEnd(1, None, a), RefEnd(1, None, b)), 3)
    ]


def test_an_apart_pair_is_planned_as_a_tag_pair_that_joins_no_link() -> None:
    """layout-0635: an apart pair gets its own tag pair; the link whose ends hold it stays whole."""
    a, b, c = (PinRef(s, "p") for s in "abc")
    link = CrossLink("n", tuple(Attach(None, 0, 0, p, net="n") for p in (a, b, c)))
    flow: Any = SimpleNamespace(columns=(), cross_links=[link])
    nets: Any = [SimpleNamespace(id="n", tagged=(), apart=((b, c),))]
    got = across(flow, dict.fromkeys("abc", 1), nets)
    assert [[e.pin for e in r.ends] for r in got] == [[b, c]]


def test_apart_pairs_sharing_a_pin_are_one_tag_pair() -> None:
    """layout-0635 (R3008): a pin ends one tag of its net, so two apart pairs on one pin plan one tag."""
    a, b, c = (PinRef(s, "p") for s in "abc")
    flow: Any = SimpleNamespace(columns=(), cross_links=[])
    nets: Any = [SimpleNamespace(id="n", tagged=(), apart=((a, b), (b, c)))]
    got = across(flow, dict.fromkeys("abc", 1), nets)
    assert [[e.pin for e in r.ends] for r in got] == [[a, b, c]]


def test_a_boundary_pin_with_a_drawn_and_an_undrawn_conductor_is_stubbed() -> None:
    """el-0108: x.e is wired to y on its page and leaves the unit to a pin outside the problem; the drawn wire does not carry the one that leaves."""
    syms, nets, _, (x, y) = _pair(200)
    facts = Facts(units=(Unit("U1", None, (x,)),), far_ends=((x, y), (y, x), (x, PinRef("out", "e"))), groups=((x, y),))
    got = _account(syms, nets, facts)
    assert got.ink == {(x, y), (y, x)}
    assert x in {e.pin for r in got.refs for e in r.ends}
    assert x not in got.carried


def test_a_piece_whose_references_pair_among_themselves_is_joined_to_the_rest_by_one_pair_not_a_stub() -> None:
    """BANK-PIECES-JOINED (R1711, layout-0508 A21): a 4-pin link over three pages, tagged a-b and c-d, with b and c on page 2 in
    different rows and no wire between them: the pieces {a, b} and {c, d} are both touched by a tag and neither is ended, so the ledger
    hands the loop one join pair with an end in each piece and plans no stub. Red when `_made` asks "a reference stands at this pin"."""
    syms = [side(n, 100, 100) for n in "abcd"]
    a, b, c, d = (PinRef(n, "e") for n in "abcd")
    facts = Facts(units=(), far_ends=((a, b), (b, a), (c, d), (d, c)), groups=((a, b, c, d),))
    planned = (Ref("m", RefKind.TAG, (RefEnd(1, None, a), RefEnd(2, None, b)), 0), Ref("m", RefKind.TAG, (RefEnd(2, None, c), RefEnd(3, None, d)), 0))
    pages = (
        PagePlan(1, (RowPlan(("a",), ("a",)),), ()),
        PagePlan(2, (RowPlan(("b",), ("b",)), RowPlan(("c",), ("c",))), ()),
        PagePlan(3, (RowPlan(("d",), ("d",)),), ()),
    )
    got = account(
        PlacementProblem(AREA, tuple(syms), (net("m", "a.e", "b.e", "c.e", "d.e"),), facts), NO_FLOW, {"a": 1, "b": 2, "c": 2, "d": 3}, planned, pages
    )
    assert got.refs == ()
    ((net_id, (near, far)),) = got.unjoined
    assert net_id == "m"
    assert {near, far} & {a, b}
    assert {near, far} & {c, d}


def _copy_account(*, fanned: bool):
    """`account` on a and b, a required pair on two pages: a COPY stands at c (a's page, wired to a) and at b, a tag at a; b has ink to d."""

    syms = [side(n, 100, 100) for n in "abczd"]
    a, b, c, z, d = (PinRef(n, "e") for n in "abczd")
    facts = Facts(units=(), far_ends=((a, b), (b, a), (a, c), (c, a), (b, d), (d, b)), groups=((a, b),))
    planned = (
        Ref("m", RefKind.COPY, (RefEnd(1, None, c), RefEnd(2, None, b)), 0),
        Ref("m", RefKind.TAG, (RefEnd(1, None, a), RefEnd(1, None, z)), 0),
    )
    pages = (
        PagePlan(1, (RowPlan(("a", "c", "z"), ("a", "c", "z")),), ()),
        PagePlan(2, (RowPlan(("c:b", "d"), ("c:b", "d")),), ()),
    )
    problem = PlacementProblem(AREA, tuple(syms), (net("m", "a.e", "b.e", "c.e", "z.e", "d.e"),), facts)
    fan = Fan("f", ("m",), (Attach("c:b", 0, 0, b, net="m"),), (), None, 1, "H")
    flow: Any = SimpleNamespace(fans=[fan] if fanned else [], columns=(), cross_links=())
    return account(problem, flow, {"a": 1, "c": 1, "z": 1, "b": 2, "c:b": 2, "d": 2}, planned, pages), (a, b)


def test_a_copy_joins_no_pins_so_a_group_whose_ends_it_touches_is_joined_by_a_pair() -> None:
    """KI-710 (R1819, CL1): a copy covers its own conductor to its hub, so a is not joined to b: a is touched by a tag, so the ledger
    hands the loop one join pair a-b."""
    got, (a, b) = _copy_account(fanned=False)
    assert [pair for _, pair in got.unjoined] == [(a, b)]


def test_a_pin_the_loop_joins_gets_no_leg_for_the_conductor_the_join_carries() -> None:
    """KI-710 (R1819): b is a fan pin with ink to d and the undrawn conductor to a; the loop's pair a-b carries it, so no leg stands at b."""
    got, (_, b) = _copy_account(fanned=True)
    assert len(got.unjoined) == 1
    assert not [r for r in got.refs if r.kind is RefKind.STUB and b in {e.pin for e in r.ends}]


def test_a_pieces_marked_pin_is_the_same_in_every_order_of_its_pins() -> None:
    """BANK-PIECES-JOINED (R1717): the pin a piece is marked at follows the far-end order the model gives, not the order of the group's pins."""

    from fransys_layout.core.cut_pieces import hole_pin

    a, b, c, out = (PinRef(n, "e") for n in ("a", "b", "c", "out"))
    far_ends = ((b, out), (a, out), (c, out))
    net_of = {a: "m", b: "m", c: "m"}
    assert {hole_pin(list(order), far_ends, net_of) for order in permutations((a, b, c))} == {b}


def test_a_lane_passes_its_net_through_a_cell_and_between_cells_so_the_ledger_sees_the_pins_joined() -> None:
    """layout-0508 A21: a terminal cell's two pins on one net and the lane wire to the cell below are drawn together: no join, no stub."""
    from fransys_layout.core.cut_pieces import trunked
    from fransys_layout.core.flow_values import Cell

    terminal, relay = PinRef("x1", "n"), PinRef("k1", "in")
    lane: Any = SimpleNamespace(cells=(Cell("x1", "R0", "n", "s"), Cell("k1", "R0", "in", "out")))
    flow: Any = SimpleNamespace(fans=(), cross_links=(), columns=(SimpleNamespace(id="c", lanes=(lane,)),))
    net_of = {terminal: "n", PinRef("x1", "s"): "n", relay: "n", PinRef("k1", "out"): "m"}
    pairs = trunked(flow, {"c": 1}, net_of)
    assert (terminal, PinRef("x1", "s")) in pairs
    assert (PinRef("x1", "s"), relay) in pairs
    assert not any(relay in pair and PinRef("k1", "out") in pair for pair in pairs)  # two nets through one cell join nothing
    assert trunked(flow, {}, net_of) == set()  # a column on no page of this cut draws no lane


def test_a_bundles_lanes_are_tied_per_net_so_one_lanes_tag_never_carries_the_other_lane() -> None:
    """R1902 (CL1): the pins of two lanes of one fan on one page share no wire; a plain fan's attachments still share its trunk."""
    from fransys_layout.core.cut_pieces import trunked

    def fan(lanes: int) -> Any:
        attach = [Attach("c", ln, 0, PinRef(f"s{ln}", "p"), net=f"n{ln}") for ln in range(2)]
        return Fan("f", ("n0", "n1"), tuple(attach), (), None, lanes, "S")

    pins = (PinRef("s0", "p"), PinRef("s1", "p"))
    where = {"c": 1}
    for lanes, tied in ((2, False), (1, True)):
        flow: Any = SimpleNamespace(fans=(fan(lanes),), cross_links=(), columns=())
        assert ((pins[0], pins[1]) in trunked(flow, where, {})) is tied


def test_an_arrow_joins_each_lane_it_stands_for_to_that_lanes_pin_at_the_other_end() -> None:
    """R1902 (CL1): with the per-net tie of a bundle, the arrow's `also` pins are the only link of a second lane across the cut."""
    from fransys_layout.core.cut_pieces import pairs

    a1, b1, a2, b2 = (PinRef(n, "p") for n in ("a1", "b1", "a2", "b2"))
    ref = Ref("f", RefKind.ARROW, (RefEnd(1, "c", a1, also=(b1,)), RefEnd(2, "c", a2, also=(b2,))), 0)
    got = pairs([ref], {a1: "n0", a2: "n0", b1: "n1", b2: "n1"})
    assert (b1, b2) in got
    assert (a1, a2) in got
    assert (a1, b2) not in got


@st.composite
def _fan_cuts(draw: st.DrawFn) -> tuple[list[int], list[int], list[int], list[int]]:
    """A two-lane fan over a sequence cut into pages and rows: each position's page, row and lane, and the two hubs."""
    size = draw(st.integers(4, 9))
    steps = st.lists(st.integers(0, 1), min_size=size - 1, max_size=size - 1)
    page = list(accumulate(draw(steps), initial=0))
    row: list[int] = [0]
    for new_page, new_row in zip(draw(steps), draw(steps), strict=True):
        row.append(0 if new_page else row[-1] + new_row)
    lane_of = draw(st.lists(st.integers(0, 1), min_size=size, max_size=size))
    assume(lane_of.count(0) > 1 and lane_of.count(1) > 1)
    hubs = [draw(st.sampled_from([i for i in range(size) if lane_of[i] == k])) for k in (0, 1)]
    return page, row, lane_of, hubs


def _drawn(acc: Any, planned: list[Ref], lane_of: list[int], spot: list[tuple[int, int]]) -> tuple[UnionFind[str], set[PinRef]]:
    """The drawn pieces: ink, a lane's trunk ink per (page, row), arrow ends, equal-lane `also` and join pairs; the pins a reference carries."""
    uf: UnionFind[str] = UnionFind()
    carried = set[PinRef]()
    for i, j in permutations(range(len(spot)), 2):
        if spot[i] == spot[j] and lane_of[i] == lane_of[j]:
            uf.union(f"{PinRef(f's{i}', 'e')}", f"{PinRef(f's{j}', 'e')}")
    for a, b in [*acc.ink, *(pair for _, pair in acc.unjoined)]:
        uf.union(f"{a}", f"{b}")
    for ref in planned:
        for a, b in permutations(ref.ends, 2):
            uf.union(f"{a.pin}", f"{b.pin}")
            for p, q in ((p, q) for p in a.also for q in b.also if lane_of[int(p.sym[1:])] == lane_of[int(q.sym[1:])]):
                uf.union(f"{p}", f"{q}")
    for ref in (*acc.refs, *planned):
        carried |= {p for e in ref.ends for p in (e.pin, *e.also) if p}
    return uf, carried


@given(_fan_cuts())
@settings(deadline=None, max_examples=300)
def test_every_conductor_of_a_cut_fan_is_drawn_whole_or_carried_at_both_ends_by_a_reference(case: Any) -> None:
    """KI-767 guard (R1938): the oracle is the drawn pieces (ink, a lane's trunk ink per page and row, arrow ends)."""
    page, row, lane_of, hubs = case
    size = len(page)
    pin = [PinRef(f"s{i}", "e") for i in range(size)]
    lanes = tuple(tuple((i, pin[i]) for i in range(size) if lane_of[i] == k) for k in (0, 1))
    conductors = [(pin[i], pin[hubs[lane_of[i]]]) for i in range(size) if i != hubs[lane_of[i]]]
    facts = Facts(far_ends=(*conductors, *((b, a) for a, b in conductors)), groups=tuple(conductors))
    nets = [net(f"n{k}", *(f"s{i}.e" for i in range(size) if lane_of[i] == k)) for k in (0, 1)]
    attach = [Attach(None, 0, 0, pin[i], lane_of[i], net=f"n{lane_of[i]}") for i in range(size)]
    fan = Fan("f", ("n0", "n1"), tuple(attach[h] for h in hubs), tuple(a for i, a in enumerate(attach) if i not in hubs), None, 2, "S")
    planned = []
    for b in (b for b in range(size - 1) if (page[b], row[b]) != (page[b + 1], row[b + 1])):
        ends = lane_ends(lanes, ((b, f"s{b}"), (b + 1, f"s{b + 1}")), (dict(enumerate(page)), dict(enumerate(row)), defaultdict(int)))
        if ends:
            planned.append(Ref(f"n{lane_of[b]}", RefKind.ARROW, ends, b))
    plan = tuple(
        PagePlan(p, tuple(RowPlan(tuple(f"s{i}" for i in range(size) if (page[i], row[i]) == (p, r)), ()) for r in sorted(set(row))), ())
        for p in sorted(set(page))
    )
    problem = PlacementProblem(AREA, tuple(side(f"s{i}", 100, 100) for i in range(size)), tuple(nets), facts)
    acc = account(problem, replace(NO_FLOW, fans=(fan,)), {f"s{i}": page[i] for i in range(size)}, planned, plan)
    drawn, carried = _drawn(acc, planned, lane_of, list(zip(page, row, strict=True)))
    for a, b in conductors:
        assert drawn.find(f"{a}") == drawn.find(f"{b}") or (a in carried and b in carried), (a, b)


def _stub_env(lane_ends: tuple[tuple[int, int] | None, ...]) -> tuple[MarkEnv, Ref, list[RefEnd]]:
    """A page with one trunk of a 2-lane bundle, no leg lines, and a TRUNK_END stub end at each pole's pin (R3472)."""
    pins = [PinRef(f"s{k}", "p") for k in (0, 1)]
    attach = tuple(Attach(None, 0, k, pins[k], k, net=f"n{k}") for k in (0, 1))
    fan = Fan("f", ("n0", "n1"), (), attach, None, 2, "S")
    trunk = Trunk("f", 1, 256, 498, 530, 2, 0, lane_ends)
    options = core_options(marker_boxes=MARKERS, marker_vertical=frozenset({"R90", "R270", "MR90", "MR270"}))
    env = MarkEnv(options, Size(1312, 854), {}, {}, {(1, "f"): (trunk,)}, {"f": fan})
    ref = Ref("n0", RefKind.STUB, (), 0)
    ends = [RefEnd(1, None, p, row=0, stand=StandClass.TRUNK_END) for p in pins]
    return env, ref, ends


def test_one_stub_per_pin_with_no_leg_line_stands_on_its_own_poles_lane_end() -> None:
    """P2 (R1938): lane_ends ((498, 498), (530, 530)) and no leg line: pole 0's stub abuts x=498, pole 1's x=530."""
    env, ref, ends = _stub_env(((498, 498), (530, 530)))
    for end in ends:
        assert end.pin is not None
        pole = int(end.pin.sym[1:])
        ref = replace(ref, net=f"n{pole}")
        stand = pinned_stand(env, ref, end)
        assert marker_box_at(stand.x, stand.y, env.options, stand.orient, (None, "tag")).x == (498, 530)[pole], end


def test_a_trunk_end_stub_stands_at_the_fans_trunk_in_its_own_row_not_the_first_of_the_page() -> None:
    """R3498: the first trunk of the page lacks pole 1's lane end; the trunk in the end's row (0) has it, so the stub stands at x=530 there."""
    env, ref, ends = _stub_env(((498, 498), (530, 530)))
    first = Trunk("f", 1, 100, 498, 498, 2, 1, ((498, 498), None))
    own = Trunk("f", 1, 256, 498, 530, 2, 0, ((498, 498), (530, 530)))
    env = replace(env, trunks={(1, "f"): (first, own)})
    stand = pinned_stand(env, replace(ref, net="n1"), ends[1])
    assert marker_box_at(stand.x, stand.y, env.options, stand.orient, (None, "tag")).x == 530


def test_a_bundled_stub_whose_pole_has_no_lane_end_raises_naming_the_stub_and_the_pole() -> None:
    env, ref, ends = _stub_env(((498, 498), None))
    with pytest.raises(CoreError, match=r"pole 1 of the bundle has no lane end for the stub at s1.p"):
        pinned_stand(env, replace(ref, net="n1"), ends[1])


@pytest.mark.parametrize("pole", [0, 1, 2])
def test_one_pole_has_one_end_at_a_cut_a_pole_an_arrow_end_stands_for_takes_no_stub(pole: int) -> None:
    """R3484: of a bundle's poles at a cut end, the lead's own stub stays; each other pole an arrow end stands for is carried, not stubbed."""
    pins = [PinRef(f"s{k}", "p") for k in range(3)]
    fan = Fan("f", ("n0", "n1", "n2"), tuple(Attach("c", 0, k, pins[k], k, net=f"n{k}") for k in range(3)), (), None, 3, "S")
    arrow = Ref("f", RefKind.ARROW, (RefEnd(1, "c", PinRef("a", "x"), 0, StandClass.PIN, also=(pins[1], pins[2])),), 0)
    plan = PagePlan(1, (RowPlan(("c",), ()),), ())
    assert _pole_carried(fan, pins[pole], (plan, 0), [arrow]) == (pole != 0)  # the arrow's lead is pole 0: its end is the lane's own


@pytest.mark.parametrize(("rank_k10", "rank_k9", "named"), [(0, 1, "k10"), (1, 0, "k9")])
def test_a_far_groups_copy_and_stub_end_on_the_same_pin_of_its_page_by_rank_not_id_text(rank_k10: int, rank_k9: int, named: str) -> None:
    """KI-567, KI-572 (RANK-INVARIANCE R3): copies and _fan_refs name a page pin by symbol rank; swapped ranks swap it."""
    from fransys_layout.core.cut_ledger import _fan_refs, copies
    from fransys_layout.core.order import pin_keys

    def leg(col: str, pin: str, cell: int) -> Attach:
        return Attach(col, 0, cell, PinRef(pin, "n"), net="n")

    fan = Fan("f", ("n",), (Attach("c0", 0, 0, PinRef("t0", "e"), net="n"),), (leg("c1", "k10", 0), leg("c1", "k9", 1)), "t0", 1, "s")
    flow = SimpleNamespace(fans=(fan,))
    where = {"c0": 1, "c1": 2}
    ranks = {"t0": 2, "k10": rank_k10, "k9": rank_k9}
    syms = [SimpleNamespace(id=i, rank=r) for i, r in ranks.items()]
    lone = SimpleNamespace(id="n", cut=True, pins=(PinRef("t0", "e"),))
    problem = SimpleNamespace(symbols=syms, nets=[lone, SimpleNamespace(id="m", cut=False, pins=(PinRef("k10", "n"), PinRef("k9", "n")))])
    (copy,) = copies(flow, where, {"f"}, pin_keys(problem))  # ty: ignore[invalid-argument-type]  # a SimpleNamespace stands for FlowGraph and PlacementProblem
    stubs, _ = _fan_refs(problem, flow, where)  # ty: ignore[invalid-argument-type]  # SimpleNamespace stands for PlacementProblem and FlowGraph
    stub_end = next(e for s in stubs for e in s.ends if e.page == 2)
    assert copy.ends[0].pin == stub_end.pin == PinRef(named, "n")


def test_a_bundled_fan_on_three_pages_gets_a_copy_per_conductor_ending_on_each_page_beyond_the_hubs() -> None:
    """WHERE-WIRED "a copy per conductor" (R6259) and KI-495: each net of a two-pole bundle gets its copy, with an end on both far pages."""
    from fransys_layout.core.cut_ledger import copies

    far = (("c1", "k"), ("c2", "m"))
    poles = [Attach(c, 0, j, PinRef(s, f"p{j}"), j, net=f"n{j}") for c, s in far for j in range(2)]
    fan = Fan("f", ("n0", "n1"), (Attach("c0", 0, 0, PinRef("t", "e"), net="n0"),), tuple(poles), "t", 2, "s")
    keys = {a.pin: (0, i) for i, a in enumerate(poles)}
    got = copies(SimpleNamespace(fans=(fan,)), {"c0": 1, "c1": 2, "c2": 3}, {"f"}, keys)  # ty: ignore[invalid-argument-type]  # a SimpleNamespace stands for FlowGraph
    assert [(r.net, [(e.page, e.pin) for e in r.ends]) for r in got] == [
        ("n0", [(2, PinRef("k", "p0")), (3, PinRef("m", "p0"))]),
        ("n1", [(2, PinRef("k", "p1")), (3, PinRef("m", "p1"))]),
    ]


def test_a_bundled_pole_whose_pins_stand_on_the_hubs_page_gets_no_copy() -> None:
    """A copy ends only on a page that holds a pin of its own net: the pole held on the hub's page needs none (R6259)."""
    from fransys_layout.core.cut_ledger import copies

    poles = (Attach("c1", 0, 0, PinRef("k", "p0"), 0, net="n0"), Attach("c0", 0, 1, PinRef("k", "p1"), 1, net="n1"))
    fan = Fan("f", ("n0", "n1"), (Attach("c0", 0, 0, PinRef("t", "e"), net="n0"),), poles, "t", 2, "s")
    keys = {PinRef("k", "p0"): (0, 0), PinRef("k", "p1"): (0, 1)}
    got = copies(SimpleNamespace(fans=(fan,)), {"c0": 1, "c1": 2}, {"f"}, keys)  # ty: ignore[invalid-argument-type]  # a SimpleNamespace stands for FlowGraph
    assert [(r.net, [(e.page, e.pin) for e in r.ends]) for r in got] == [("n0", [(2, PinRef("k", "p0"))])]


# what a loss withdraws and the plan it makes (ACCOUNT-IN-PLAN, R3430)


def _pins_case(pages: tuple[int, ...]):
    """One net of one fan on `pages` (a page per pin): its fan, every conductor end, and the ends drawn on one page."""
    pins = tuple(PinRef(f"s{i}", "e") for i in range(len(pages)))
    attach = [Attach(None, 0, 0, p, net="n") for p in pins]
    fan = Fan("f", ("n",), tuple(attach[:1]), tuple(attach[1:]), None, 1, "S")
    far_ends = tuple((a, b) for a in pins for b in pins if a != b)
    ink = frozenset((a, b) for a, b in far_ends if pages[pins.index(a)] == pages[pins.index(b)])
    return pins, fan, far_ends, ink


def _placed(far_ends) -> set[str]:
    """The symbols a page holds: every pin of a conductor end, but those a test names off the pages."""
    return {p.sym for pair in far_ends for p in pair} - {"out"}


def _single_losses(pins: tuple[PinRef, ...]) -> list[Refused]:
    return [Refused("n", c) for k in (1, 2) for c in combinations(pins, k)]


def _joined(pins: tuple[PinRef, ...], losses: list[Refused], groups: tuple[Refused, ...]) -> list[set[PinRef]]:
    """The oracle: the live pins are one trunk (its arrows join the pages), and each carrier group joins its pins. It never calls `withdrawn`."""
    down = {p for r in losses for p in r.ends or ()}
    classes = [{p for p in pins if p not in down}, *(set(g.ends or ()) for g in groups)]
    merged: list[set[PinRef]] = []
    for c in classes:
        hit = [m for m in merged if m & c]
        merged = [m for m in merged if m not in hit] + [c.union(*hit)]
    return merged


def _plan_of_loss(pages: tuple[int, ...], loss: Refused):
    """`(groups, stood, far_ends, ink, pins)`: the loop's plan step on the fan, with a stub and a copy end at every pin."""
    pins, fan, far_ends, ink = _pins_case(pages)
    gone = withdrawn([loss], far_ends, ink, ([fan], []))
    groups = whole([loss], far_ends, ink, (gone, _placed(far_ends)), ([fan], []))[0]
    stubs = Ref(
        "n",
        RefKind.STUB,
        tuple(
            RefEnd(pg, None, p, stand=StandClass.TRUNK_END, far=tuple(b for a, b in far_ends if a == p and (a, b) not in ink))
            for p, pg in zip(pins, pages, strict=True)
        ),
        0,
    )
    copy = Ref("n", RefKind.COPY, tuple(RefEnd(pg, "c", p, 0, StandClass.TRUNK_END) for p, pg in zip(pins, pages, strict=True)), 0)
    return groups, restood([stubs, copy], set(loss.ends or ()), groups, gone, ink), far_ends, ink, pins


@pytest.mark.rule("REFERENCE-PAIR")
@pytest.mark.parametrize("pages", list(product((1, 2), repeat=3)))
def test_every_conductor_end_is_reached_after_any_loss_of_one_pin_or_two(pages: tuple[int, ...]) -> None:
    """G2, loss half: every `(near, far)` end of a fan on up to two pages is on one trunk with its far pin, or in a carrier group."""
    for loss in _single_losses(_pins_case(pages)[0]):
        groups, _, far_ends, _, pins = _plan_of_loss(pages, loss)
        classes = _joined(pins, [loss], groups)
        assert [(a, b) for a, b in far_ends if not any(a in c and b in c for c in classes)] == [], (pages, loss.ends)


@pytest.mark.rule("REFERENCE-PAIR")
@pytest.mark.parametrize("pages", list(product((1, 2), repeat=3)))
def test_a_conductor_end_at_a_lost_pin_is_named_once(pages: tuple[int, ...]) -> None:
    """R2766 D: a far pin a carrier group names is dropped from the stub end that listed it; an end left with no far pin goes."""
    for loss in _single_losses(_pins_case(pages)[0]):
        groups, stood, far_ends, *_ = _plan_of_loss(pages, loss)
        down = set(loss.ends or ())
        listed = {(e.pin, f) for r in stood if r.kind is RefKind.STUB for e in r.ends for f in e.far}
        for a, b in far_ends:
            if a in down or b in down:
                joined = any(a in g.ends and b in g.ends for g in groups)
                assert joined + ((a, b) in listed) == 1, (pages, loss.ends, a, b)


@pytest.mark.rule("REFERENCE-PAIR")
@pytest.mark.parametrize("pages", list(product((1, 2), repeat=3)))
def test_an_end_at_a_lost_pin_is_asked_again_from_the_ink_the_loss_leaves(pages: tuple[int, ...]) -> None:
    """CL2: a lost pin draws no wire, so a copy end at it stands at its pin whatever live pins share its page."""
    for loss in _single_losses(_pins_case(pages)[0]):
        _, stood, *_ = _plan_of_loss(pages, loss)
        (copy,) = [r for r in stood if r.kind is RefKind.COPY]
        assert {e.pin: e.stand for e in copy.ends if e.pin in set(loss.ends or ())} == dict.fromkeys(loss.ends or (), StandClass.PIN)


@pytest.mark.rule("REFERENCE-PAIR")
def test_a_loss_that_withdraws_nothing_gets_no_carrier() -> None:
    """R3430 Q2: a lost pin on no fan with no conductor between lost pins leaves every conductor on its drawn wire."""
    _, fan, far_ends, ink = _pins_case((1, 1))
    alone = PinRef("z", "e")
    loss = Refused("n", (alone,))
    assert whole([loss], far_ends, ink, (withdrawn([loss], far_ends, ink, ([fan], [])), _placed(far_ends)), ([fan], []))[0] == ()


@pytest.mark.rule("REFERENCE-PAIR")
def test_a_lone_lost_pin_with_no_page_partner_is_joined_to_the_pins_its_arrows_carry() -> None:
    """KI-1122: Q:4 alone on page 2, F:1 on page 1 and G:1 on page 3: the star {Q4, F1, G1} joins it to both."""
    q, f, g = (PinRef(s, "e") for s in "QFG")
    fan = Fan("f", ("n",), (Attach(None, 0, 0, q, net="n"),), (Attach(None, 0, 0, f, net="n"), Attach(None, 0, 0, g, net="n")), None, 1, "S")
    far_ends = tuple((a, b) for a in (q, f, g) for b in (q, f, g) if a != b)
    gone = withdrawn([Refused("n", (q,))], far_ends, frozenset(), ([fan], []))
    assert gone == {(q, f), (f, q), (q, g), (g, q)}
    assert [r.ends for r in whole([Refused("n", (q,))], far_ends, frozenset(), (gone, _placed(far_ends)), ([fan], []))[0]] == [(q, f, g)]


@pytest.mark.rule("REFERENCE-PAIR")
def test_a_lost_pin_with_a_live_page_partner_is_grown_by_the_partner_alone() -> None:
    """R3430 Q6 (b): K:1 shares page 2 with Q:4, so the group is {Q4, K1}, as main grew it; F:1 and G:1 ride the arrows and join by K1."""
    q, k, f, g = (PinRef(s, "e") for s in "QKFG")
    pins = (q, k, f, g)
    fan = Fan("f", ("n",), (Attach(None, 0, 0, q, net="n"),), tuple(Attach(None, 0, 0, p, net="n") for p in pins[1:]), None, 1, "S")
    far_ends = tuple((a, b) for a in pins for b in pins if a != b)
    ink = frozenset({(q, k), (k, q)})
    gone = withdrawn([Refused("n", (q,))], far_ends, ink, ([fan], []))
    assert [r.ends for r in whole([Refused("n", (q,))], far_ends, ink, (gone, _placed(far_ends)), ([fan], []))[0]] == [(q, k)]


@pytest.mark.rule("REFERENCE-PAIR")
def test_a_drawn_link_at_a_lost_pin_is_not_named_by_the_loss() -> None:
    """Spec case 3: J:1 on no fan is linked to Q:4 (lost with it) and to L:1; the J1-L1 link is drawn still, so no group names L1."""
    q, j, lamp, f = (PinRef(s, "e") for s in "QJLF")
    fan = Fan("f", ("n",), (Attach(None, 0, 0, q, net="n"),), (Attach(None, 0, 0, f, net="n"),), None, 1, "S")
    far_ends = ((q, f), (f, q), (q, j), (j, q), (j, lamp), (lamp, j))
    ink = frozenset({(q, j), (j, q), (j, lamp), (lamp, j)})
    loss = Refused("n", (q, j))
    gone = withdrawn([loss], far_ends, ink, ([fan], []))
    assert (j, lamp) not in gone
    assert lamp not in (whole([loss], far_ends, ink, (gone, _placed(far_ends)), ([fan], []))[0][0].ends or ())


@pytest.mark.rule("REFERENCE-PAIR")
def test_a_lost_link_of_two_pins_no_conductor_joins_still_gets_its_carrier() -> None:
    """A terminal's side pin ends the lost wire while its conductors stand on the other side: the wire is withheld, so its pins are one group."""
    s, n = PinRef("x", "s"), PinRef("q", "in")
    far_ends = ((PinRef("x", "n"), n), (n, PinRef("x", "n")))
    loss = Refused("n", (s, n))
    assert [
        r.ends
        for r in whole(
            [loss], far_ends, frozenset(far_ends), (withdrawn([loss], far_ends, frozenset(far_ends), ([], [])), _placed(far_ends)), ([], [])
        )[0]
    ] == [(s, n)]


@pytest.mark.rule("REFERENCE-PAIR")
def test_a_lone_lost_fan_pin_whose_conductor_leaves_the_pages_is_a_one_pin_group() -> None:
    """A pin wired out of the set rides its fan's stub: when its leg is withheld nothing else carries that conductor, so it stands a stub."""
    a, b, out = PinRef("a", "e"), PinRef("b", "e"), PinRef("out", "e")
    fan = Fan("f", ("n",), (Attach(None, 0, 0, a, net="n"),), (Attach(None, 0, 0, b, net="n"),), None, 1, "S")
    far_ends = ((a, out), (b, out))
    loss = Refused("n", (a,))
    gone = withdrawn([loss], far_ends, frozenset(), ([fan], []))
    assert gone == {(a, out)}
    assert [r.ends for r in whole([loss], far_ends, frozenset(), (gone, _placed(far_ends)), ([fan], []))[0]] == [(a,)]


@pytest.mark.rule("REFERENCE-PAIR")
def test_a_fan_pin_whose_every_conductor_rides_the_lost_pins_leg_is_withheld_with_it() -> None:
    """STUB-STAND-CLASS: J1 and J2 reach only the lost driver A over the fan's trunk, so no wire stands there: both taps go, with A."""
    a, j1, j2 = (PinRef(s, "e") for s in ("A", "J1", "J2"))
    fan = Fan("f", ("n",), (Attach(None, 0, 0, a, net="n"),), (Attach(None, 0, 0, j1, net="n"), Attach(None, 0, 0, j2, net="n")), None, 1, "S")
    far_ends = ((a, j1), (j1, a), (a, j2), (j2, a))
    loss = Refused("n", (a,))
    gone = withdrawn([loss], far_ends, frozenset(far_ends), ([fan], []))
    _, down = whole([loss], far_ends, frozenset(far_ends), (gone, _placed(far_ends)), ([fan], []))
    assert set(down) == {a, j1, j2}


@pytest.mark.rule("REFERENCE-PAIR")
def test_a_page_partner_whose_conductors_all_go_is_no_live_partner_so_the_riders_are_named() -> None:
    """STUB-STAND-CLASS (2x6 U9.C2): the partner J2 of the lost driver A only rode A's leg and goes too; J1, riding an arrow, joins the group."""
    a, j1, j2 = (PinRef(s, "e") for s in ("A", "J1", "J2"))
    fan = Fan("f", ("n",), (Attach(None, 0, 0, a, net="n"),), (Attach(None, 0, 0, j1, net="n"), Attach(None, 0, 0, j2, net="n")), None, 1, "S")
    far_ends = ((a, j1), (j1, a), (a, j2), (j2, a))
    ink = frozenset({(a, j2), (j2, a)})
    loss = Refused("n", (a,))
    gone = withdrawn([loss], far_ends, ink, ([fan], []))
    groups, down = whole([loss], far_ends, ink, (gone, _placed(far_ends)), ([fan], []))
    assert [r.ends for r in groups] == [(a, j2, j1)]
    assert set(down) == {a, j1, j2}


def _bundle_loss(loss: Refused) -> tuple[list[Ref], dict[PinRef, str]]:
    """A 3-lane bundle fan (drivers B on page 1, legs X on page 1 and Q on page 2) cut by an arrow and a leg stub, after `loss`."""
    b, x, q = ([PinRef(f"{s}{k}", "e") for k in range(3)] for s in "BXQ")
    legs = tuple(Attach(c, 0, k, p[k], k, net=f"n{k}") for c, p in (("d", x), ("e", q)) for k in range(3))
    fan = Fan("f", ("n0", "n1", "n2"), tuple(Attach("c", 0, k, b[k], k, net=f"n{k}") for k in range(3)), legs, None, 3, "S")
    far_ends = tuple(pair for k in range(3) for pair in ((b[k], x[k]), (x[k], b[k]), (b[k], q[k]), (q[k], b[k])))
    ink = frozenset(pair for pair in far_ends if "Q" not in (pair[0].sym[0], pair[1].sym[0]))  # B-X share page 1; B-Q rides the arrow
    arrow = Ref(
        "f",
        RefKind.ARROW,
        (RefEnd(1, "c", b[0], 0, StandClass.PIN, also=(b[1], b[2])), RefEnd(2, "e", q[0], 0, StandClass.PIN, also=(q[1], q[2]))),
        0,
    )
    stub = Ref("n0", RefKind.STUB, (RefEnd(1, "c", b[0], 0, StandClass.LEG, also=(b[1], b[2]), far=tuple(q)),), 0)
    pages = (PagePlan(1, (RowPlan(("c", "d"), ()),), ()), PagePlan(2, (RowPlan(("e",), ()),), ()))
    gone = withdrawn([loss], far_ends, ink, ([fan], []))
    groups, down = whole([loss], far_ends, ink, (gone, {p.sym for p in (*b, *x, *q)}), ([fan], []))
    return [*restood(arrowed([arrow, stub], [fan], pages, down.keys()), down.keys(), groups, gone, ink)], down


@pytest.mark.rule("REFERENCE-PAIR")
def test_a_lost_lead_lane_leaves_its_bundles_arrow_and_stub_to_the_lanes_that_stand() -> None:
    """R3551 (mcc_large M14): the guard hands pole 0 of a 3-lane bundle cut by an arrow; the arrow and the leg stub lead with pole 1."""
    stood, down = _bundle_loss(Refused("n0", (PinRef("B0", "e"), PinRef("X0", "e"))))
    assert PinRef("Q0", "e") in down  # the rider's leg carries nothing more
    (arrow,) = [r for r in stood if r.kind is RefKind.ARROW]
    assert [(e.pin.sym if e.pin else None, tuple(a.sym for a in e.also)) for e in arrow.ends] == [("B1", ("B2",)), ("Q1", ("Q2",))]
    stub = [
        (e.pin.sym if e.pin else None, tuple(a.sym for a in e.also), tuple(f.sym for f in e.far))
        for r in stood
        if r.kind is RefKind.STUB
        for e in r.ends
        if e.also
    ]
    assert stub == [("B1", ("B2",), ("Q1", "Q2"))]


@pytest.mark.rule("REFERENCE-PAIR")
@pytest.mark.parametrize(("second", "kept"), [(False, 0), (True, 2)], ids=["end-of-the-line", "relay"])
def test_an_arrow_to_a_page_with_no_pin_left_goes_unless_its_lane_relays(kept: int, *, second: bool) -> None:
    """R3551 (bank:41): the one lane's only pin on page 2 is lost; its arrow goes, but a second arrow leaving page 2 keeps both."""
    a, k, m = (PinRef(s, "e") for s in "AKM")
    fan = Fan("f", ("n",), (Attach("a", 0, 0, a, net="n"),), (Attach("k", 0, 0, k, net="n"), Attach("m", 0, 0, m, net="n")), None, 1, "S")
    arrows = [Ref("f", RefKind.ARROW, (RefEnd(1, "k", k, 0, StandClass.PIN), RefEnd(2, "a", a, 0, StandClass.PIN)), 0)]
    if second:
        arrows.append(Ref("f", RefKind.ARROW, (RefEnd(2, "a", a, 0, StandClass.PIN), RefEnd(3, "m", m, 0, StandClass.PIN)), 0))
    pages = tuple(PagePlan(i, (RowPlan((c,), ()),), ()) for i, c in enumerate("kam", 1))
    assert len([r for r in arrowed(arrows, [fan], pages, {a}) if r.ends]) == kept


@pytest.mark.rule("PAGE-CUT")
def test_ref_ids_are_distinct_over_a_built_plan_and_over_the_plan_with_its_fallback_pairs() -> None:
    """R5264: every Ref of a plan of several cuts has its own id, and the pairs of two lost links of one net take the next ones."""
    syms = [free("t0"), *(elem(f"k{i}", 800, 400) for i in range(4)), free("t1"), *(elem(f"m{i}", 800, 400) for i in range(3))]
    nets = [net("feed", "t0.e", *(f"k{i}.n" for i in range(4))), net("back", "t1.e", *(f"m{i}.n" for i in range(3)))]
    cut = cut_of(syms, nets)
    plan = cut.spec.reference_plan
    assert len(plan) > 1
    ids = [r.id for r in plan]
    assert len(set(ids)) == len(ids)
    placed = SimpleNamespace(page=1, placed=tuple(SimpleNamespace(sym=s.id) for s in syms))
    lost = [Refused("feed", (PinRef("k0", "n"), PinRef("k1", "n"))), Refused("feed", (PinRef("k0", "n"), PinRef("k1", "n")))]
    extra = fallback(cut, SimpleNamespace(pages=(placed,)), lost)  # ty: ignore[invalid-argument-type]  # stand-in placement
    assert len(extra) == 2
    both = [r.id for r in (*plan, *extra)]
    assert len(set(both)) == len(both)


@pytest.mark.rule("PAGE-CUT")
def test_a_planned_arrow_at_a_pin_the_ledger_carries_is_not_planned(monkeypatch: pytest.MonkeyPatch) -> None:
    """ARROW-WITHOUT-FAN (R5541): no trunk reaches a carried pin, so `cut_pages` asks the arrows again and the arrow with no end left goes."""
    syms = [elem("k1", 700, 400), elem("k2", 600, 400), elem("k3", 600, 400)]
    nets = [net("feed", "k1.n", "k2.n", "k3.n")]
    assert [e.pin for r in refs_of(cut_of(syms, nets), "arrow") for e in r.ends] == [PinRef("k1", "n"), PinRef("k2", "n")]
    carry = account
    monkeypatch.setattr("fransys_layout.core.cut.account", lambda *a: replace(carry(*a), carried=frozenset({PinRef("k1", "n")})))
    result = cut_of(syms, nets)
    assert refs_of(result, "arrow") == []
    assert all(r.ends for r in result.spec.reference_plan)


@pytest.mark.rule("REFERENCE-PAIR")
@pytest.mark.parametrize("pin", "ensw")
def test_a_conductor_ending_at_any_pin_of_a_fan_pins_node_rides_the_fan(pin: str) -> None:
    """The fan holds a terminal's pin n; a conductor ending at its pin e, s or w is one conductor with one at n: a loss withdraws it too."""
    q, x = PinRef("q", "in"), PinRef("x", "n")
    node = [tuple(PinRef("x", p) for p in "ensw")]
    fan = Fan("f", ("n",), (Attach(None, 0, 0, q, net="n"),), (Attach(None, 0, 0, x, net="n"),), None, 1, "S")
    far = PinRef("x", pin)
    assert fan_pins([fan], node)[q] >= {far}
    assert (q, far) in withdrawn([Refused("n", (q,))], ((q, far), (far, q)), frozenset({(q, far)}), ([fan], node))


def test_stub_bundles_holds_each_bundle_with_a_lone_cut_net_with_every_pin_of_its_nets() -> None:
    """R5959: a bundle's stub may stand for any pin on its nets; a bundle with no lone cut net and an unbundled net have none."""
    a, b, cut = PinRef("F1", "in"), PinRef("F2", "in"), (CutEnd(PinRef("X1", "s")),)
    nets = (
        Net("n1", (a,), Bundle("W", 0), cut=cut),
        Net("n2", (b, PinRef("F3", "in")), Bundle("W", 1)),
        Net("n3", (PinRef("K1", "1"), PinRef("K2", "1")), Bundle("V", 0), cut=cut),
        Net("n4", (PinRef("K3", "1"),), cut=cut),
    )
    assert stub_bundles(PlacementProblem(Size(100, 100), (), nets, Facts(far_ends=()))) == (frozenset({a, b, PinRef("F3", "in")}),)


@pytest.mark.rule("REFERENCE-PAIR")
def test_two_losses_of_one_net_that_share_a_pin_are_one_group() -> None:
    """R6197: losses A-J and J-K of one net share J, so one reference joins A, J and K, not two that stack at J."""
    a, j, k = (PinRef(s, "e") for s in "AJK")
    fan = Fan("f", ("n",), (Attach(None, 0, 0, a, net="n"),), (Attach(None, 0, 0, j, net="n"), Attach(None, 0, 0, k, net="n")), None, 1, "S")
    far_ends = ((a, j), (j, a), (j, k), (k, j))
    ink = frozenset(far_ends)
    losses = [Refused("n", (a, j)), Refused("n", (j, k))]
    gone = withdrawn(losses, far_ends, ink, ([fan], []))
    groups, down = whole(losses, far_ends, ink, (gone, _placed(far_ends)), ([fan], []))
    assert [set(r.ends) for r in groups] == [{a, j, k}]
    assert set(down) == {a, j, k}


@pytest.mark.rule("REFERENCE-PAIR")
def test_a_link_and_a_lone_loss_of_one_pin_set_stay_two_groups() -> None:
    """R6211: a lone loss joins only a group naming a different pin set; the same set changes no plan."""
    from fransys_layout.core.cut_loss import _joined as _loss_joined

    a, j = (PinRef(s, "e") for s in "AJ")
    link, lone = Refused("n", (a, j)), Refused("n", (j, a))
    assert _loss_joined([(link, True), (lone, False)]) == (link, lone)
    assert len(_loss_joined([(link, True), (Refused("n", (j,)), False)])) == 1


@pytest.mark.rule("G06-WIRES")
def test_a_stood_pin_carries_its_wires_and_never_its_mate() -> None:
    """GROUND-NET-LOST: a power symbol at a mated pin draws the pin's wire; only a marker that names the partner draws the mate."""
    pin, wired, partner = _pins("abc")
    ends = [(pin, wired), (pin, partner)]
    got = carriers(ends, [[pin], [wired], [partner]], [], ((pin,), (), {}), {(pin, partner)})
    assert [(near, far) for near, far, _ in got] == [(pin, wired)]
