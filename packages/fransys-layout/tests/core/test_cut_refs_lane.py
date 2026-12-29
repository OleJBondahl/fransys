"""R544/R6544: every end of one reference names a pin of one lane of its fan (layout-0405, layout-0689)."""

from __future__ import annotations

from collections import defaultdict
from itertools import accumulate
from types import SimpleNamespace
from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from fransys_layout.core import Facts, PinRef, PlacementProblem
from fransys_layout.core.cut_ends import lane_ends, rows_of
from fransys_layout.core.cut_ledger import account
from fransys_layout.core.cut_refs import references
from fransys_layout.core.flow_values import FlowGraph
from fransys_layout.core.values import PagePlan, RefKind, RowPlan

from .cut_fixtures import AREA, net, side

STATE = SimpleNamespace(prev=None, start=0)
PLAN: Any = [(0, 1, STATE), (2, 3, STATE)]
PAGE = {0: 1, 1: 1, 2: 2, 3: 2}
RANKS: defaultdict[str, int] = defaultdict(int)  # every symbol ranks alike: ties go to the pin name
A = ((0, PinRef("A1", "p")), (2, PinRef("A2", "p")))
B = ((1, PinRef("B1", "p")), (3, PinRef("B2", "p")))


def _cut() -> Any:
    """Four columns; the page cut after position 1 crosses fan f:x."""
    bounds = [SimpleNamespace(fans=("f:x",) if b == 1 else (), nets=()) for b in range(3)]
    return SimpleNamespace(bounds=bounds, seq=[SimpleNamespace(column=f"c{i}") for i in range(4)])


def _pin_ends(lanes: tuple[Any, ...]) -> tuple[PinRef | None, ...] | None:
    arrows = [r for r in references(_cut(), PLAN, (PAGE, rows_of(PLAN), RANKS), frozenset(), ({"f:x": lanes}, ())) if r.kind is RefKind.ARROW]
    return tuple(e.pin for e in arrows[0].ends) if arrows else None


def test_both_ends_of_an_arrow_name_pins_of_one_lane() -> None:
    """The cut falls after B1: the nearest pins are B1 and A2, two lanes (R544 L1)."""
    first, second = _pin_ends((A, B)) or (None, None)
    assert first
    assert second
    assert first.sym[0] == second.sym[0] == "A"


def test_the_first_lane_in_the_fans_order_wins() -> None:
    assert _pin_ends((B, A)) == (PinRef("B1", "p"), PinRef("B2", "p"))


def test_a_lane_that_does_not_cross_the_cut_is_skipped() -> None:
    lone = ((0, PinRef("C1", "p")), (1, PinRef("C2", "p")))
    assert _pin_ends((lone, B, A)) == (PinRef("B1", "p"), PinRef("B2", "p"))


def test_a_cut_no_lane_crosses_plans_no_arrow() -> None:
    """Lane A ends before the cut, lane B starts after it (R547)."""
    before, after = ((0, PinRef("A1", "p")), (1, PinRef("A2", "p"))), ((2, PinRef("B1", "p")),)
    assert _pin_ends((before, after)) is None


def test_a_trunk_through_a_page_with_no_tap_names_no_pin_there() -> None:
    lane = ((0, PinRef("A1", "p")), (3, PinRef("A2", "p")))
    page = {0: 1, 1: 1, 2: 2, 3: 3}
    ends = lane_ends((lane,), ((1, "c1"), (2, "c2")), (page, {0: 0, 1: 0, 2: 0, 3: 0}, RANKS))
    assert [e.pin for e in ends] == [PinRef("A1", "p"), None]


def test_an_arrow_end_lists_the_pin_of_each_other_crossing_lane_on_its_page_in_also() -> None:
    """R1682: the one marker stands for every crossing lane, so its end names their pins."""
    ends = lane_ends((A, B), ((1, "c1"), (2, "c2")), (PAGE, {0: 0, 1: 0, 2: 0, 3: 0}, RANKS))
    assert [e.also for e in ends] == [(PinRef("B1", "p"),), (PinRef("B2", "p"),)]


def test_an_arrow_end_keeps_a_lane_whose_next_pin_lies_past_the_cut() -> None:
    """R6509: lane L has no page-2 pin before the row cut, and still runs through that row to its pin past it (BUNDLE-ARROW)."""
    runs_on = ((0, PinRef("A1", "p")), (1, PinRef("A2", "p")), (3, PinRef("A3", "p")))
    late = ((0, PinRef("L1", "p")), (3, PinRef("L2", "p")))
    ends = lane_ends((runs_on, late), ((1, "c1"), (2, "c2")), ({0: 1, 1: 2, 2: 2, 3: 2}, {0: 0, 1: 0, 2: 1, 3: 1}, RANKS))
    assert [e.also for e in ends] == [(PinRef("L2", "p"),), (PinRef("L2", "p"),)]


@pytest.mark.rule("BUNDLE-ARROW")
def test_an_arrow_end_names_a_lane_with_no_pin_on_its_page_by_its_nearest_pin() -> None:
    """R6544: lane L passes through page 3 without a pin there, and page 3's end names L2, its nearest, as well."""
    runs_on = ((1, PinRef("A1", "p")), (2, PinRef("A2", "p")))
    skips = ((0, PinRef("L1", "p")), (3, PinRef("L2", "p")))
    ends = lane_ends((runs_on, skips), ((1, "c1"), (2, "c2")), ({0: 1, 1: 2, 2: 3, 3: 4}, {0: 0, 1: 0, 2: 0, 3: 0}, RANKS))
    assert [(e.pin, e.also) for e in ends] == [(PinRef("A1", "p"), (PinRef("L1", "p"),)), (PinRef("A2", "p"), (PinRef("L2", "p"),))]


@st.composite
def _lane_cuts(draw: st.DrawFn) -> tuple[tuple[Any, ...], dict[int, int], dict[int, int], int]:
    """Two or three lanes with pins at random positions, random monotone pages and rows, and a boundary."""
    size = draw(st.integers(4, 9))
    page = list(accumulate(draw(st.lists(st.integers(0, 1), min_size=size - 1, max_size=size - 1)), initial=0))
    row = list(accumulate(draw(st.lists(st.integers(0, 1), min_size=size - 1, max_size=size - 1)), initial=0))
    at = st.lists(st.integers(0, size - 1), min_size=2, max_size=4, unique=True)
    lanes = tuple(tuple((i, PinRef(f"L{k}_{i}", "p")) for i in sorted(draw(at))) for k in range(draw(st.integers(2, 3))))
    return lanes, dict(enumerate(page)), dict(enumerate(row)), draw(st.integers(0, size - 2))


@pytest.mark.rule("BUNDLE-ARROW")
@given(_lane_cuts())
@settings(deadline=None, max_examples=300)
def test_an_arrow_carries_every_crossing_lane_and_each_end_names_pins_of_its_own_page(case: Any) -> None:
    """CUT-ROOT P1 (R1926, R6544): where the fan has a pin, an end names every crossing lane, off its page only when that lane has none there."""
    lanes, page_of, row_of, cut = case
    lane_of = {pin: k for k, ln in enumerate(lanes) for _, pin in ln}
    where = {pin: i for ln in lanes for i, pin in ln}
    crossing = [k for k, ln in enumerate(lanes) if min(i for i, _ in ln) <= cut < max(i for i, _ in ln)]
    has_pin = [{page_of[i] for i, _ in ln} for ln in lanes]
    ends = lane_ends(lanes, ((cut, "c0"), (cut + 1, "c1")), (page_of, row_of, RANKS))
    for end, at in zip(ends, (cut, cut + 1), strict=False):  # no crossing lane: no ends
        named = [pin for pin in (end.pin, *end.also) if pin]
        fan_here = any(page_of[at] in pages for pages in has_pin)
        assert {lane_of[pin] for pin in named} == (set(crossing) if fan_here else set())
        assert all(page_of[where[pin]] == page_of[at] or page_of[at] not in has_pin[lane_of[pin]] for pin in named)


def _lane(pins: str) -> Any:
    return tuple((int(p[1]), PinRef(p, "p")) for p in pins.split())


_FAN, _NONE = frozenset({"f:x"}), frozenset()


@pytest.mark.rule("BUNDLE-ARROW")
@pytest.mark.parametrize(
    ("lanes", "copy", "arrows"),
    [
        (("A0 A1 A2", "B0 B3 B4"), _FAN, []),
        (("A0 A1 A2", "B0 B3 B4"), _NONE, [("A0", "A1"), ("B3", "B3")]),
        (("B0 B3",), _NONE, [("B0", "B3")]),  # valve, lamp 15+19
        (("B0 B3",), _FAN, []),
        (("B2 B5",), _NONE, [("B2", "B5")]),  # mcc
        (("B0 B2 B3",), _FAN, [("B2", "B3")]),
    ],
)
def test_a_copied_fan_has_no_arrow_whose_end_lies_on_another_page(lanes: tuple[str, ...], copy: frozenset[str], arrows: list[Any]) -> None:
    """R2252: a copied fan's arrows join one page, so a row cut counts only the pins on its own page (layout-0592)."""
    row0 = SimpleNamespace(prev=None, start=1)
    plan: Any = [(0, 0, STATE), (1, 4, SimpleNamespace(prev=row0, start=3)), (5, 5, SimpleNamespace(prev=None, start=5))]
    cut: Any = SimpleNamespace(
        bounds=[SimpleNamespace(fans=("f:x",), nets=()) for _ in range(5)], seq=[SimpleNamespace(column=f"c{i}") for i in range(6)]
    )
    refs = references(cut, plan, ({0: 1, 1: 2, 2: 2, 3: 2, 4: 2, 5: 3}, rows_of(plan), RANKS), copy, ({"f:x": tuple(map(_lane, lanes))}, ()))
    assert [tuple(e.pin.sym for e in r.ends if e.pin) for r in refs if r.kind is RefKind.ARROW] == arrows


@pytest.mark.parametrize("first", ["row", "page"])
def test_a_lane_running_to_the_end_that_names_a_pin_is_bundled_at_both_ends(first: str) -> None:
    """KI-992: a row cut whose far side holds no pin of any crossing lane still bundles lane B with lane A, on both plans."""
    row0 = SimpleNamespace(prev=None, start=0)
    plan: Any = (
        [(0, 1, SimpleNamespace(prev=row0, start=1)), (2, 2, STATE)]
        if first == "row"
        else [(0, 0, STATE), (1, 2, SimpleNamespace(prev=row0, start=2))]
    )
    cut: Any = SimpleNamespace(
        bounds=[SimpleNamespace(fans=("f:x",), nets=()) for _ in range(2)], seq=[SimpleNamespace(column=f"c{i}") for i in range(3)]
    )
    page = {0: 1, 1: 1, 2: 2} if first == "row" else {0: 1, 1: 2, 2: 2}
    (arrow,) = references(cut, plan, (page, rows_of(plan), RANKS), frozenset(), ({"f:x": tuple(map(_lane, ("A0 A2", "B0 B2")))}, ()))
    assert [tuple(p.sym for p in e.also) for e in arrow.ends] == [("B0",), ("B2",)]


@pytest.mark.parametrize("listed", [(("BOX", "K9"),), (("K9", "BOX"),)])
@pytest.mark.parametrize(("kind", "pin"), [("nets", "K9"), ("fans", "K25")])
def test_a_tag_stands_at_the_wired_pin_whichever_way_its_conductor_is_listed(listed: Any, kind: str, pin: str) -> None:
    """R6504: K25 is nearer the cut, K9 has the wire over it; `far_ends` may list it from either end. An arrow ends no pin."""
    cut = _cut()
    cut.bounds[1] = SimpleNamespace(**{"fans": (), "nets": (), kind: ("f:x",)})
    lane = tuple((i, PinRef(sym, "p")) for i, sym in enumerate(("K9", "K25", "BOX")))
    conductors = tuple((PinRef(a, "p"), PinRef(b, "p")) for a, b in listed)
    (ref,) = references(cut, PLAN, (PAGE, rows_of(PLAN), RANKS), frozenset(), ({"f:x": (lane,)}, conductors))
    assert [e.pin.sym for e in ref.ends if e.pin] == [pin, "BOX"]


def test_at_one_position_an_arrow_ends_at_the_pin_with_the_conductor_over_the_cut() -> None:
    """R7113: A1 and B1 share a position and A1 sorts first; the conductor over the cut leaves B1."""
    lane = ((1, PinRef("A1", "p")), (1, PinRef("B1", "p")), (2, PinRef("C1", "p")))
    wires = ((PinRef("B1", "p"), PinRef("C1", "p")),)
    (arrow,) = references(_cut(), PLAN, (PAGE, rows_of(PLAN), RANKS), frozenset(), ({"f:x": (lane,)}, wires))
    assert [e.pin.sym for e in arrow.ends if e.pin] == ["B1", "C1"]


@pytest.mark.parametrize(
    ("pins", "pages", "wires", "tagged"),
    [
        ("A0 B1 C2", (1, 1, 2), "AB", []),  # no conductor over the cut: no tag
        ("A0 D1 C3", (1, 1, 2, 3), "AD AC", [("A0", "C3")]),  # page 2 holds no pin of the net: D is no end of A-C
        ("A0 B1 C2", (1, 2, 3), "AC CB", [("B1", "C2")]),  # A-C runs past B's page: no tag of it, the ledger joins it
    ],
)
def test_a_tag_pair_is_one_conductor_over_every_page_it_crosses(pins: str, pages: tuple[int, ...], wires: str, tagged: list[Any]) -> None:
    """R6557: a tag joins the two ends of one conductor, on the nearest pages of the net round the cut."""
    by_name = {p[0]: PinRef(p, "p") for p in pins.split()}
    conductors = tuple((by_name[a], by_name[b]) for a, b in wires.split())
    cuts = [i for i in range(len(pages) - 1) if pages[i] != pages[i + 1]]
    plan: Any = [(a, b, STATE) for a, b in zip((0, *(c + 1 for c in cuts)), (*cuts, len(pages) - 1), strict=True)]
    bounds = [SimpleNamespace(fans=(), nets=("f:x",)) for _ in pages[1:]]
    cut: Any = SimpleNamespace(bounds=bounds, seq=[SimpleNamespace(column=f"c{i}") for i in range(len(pages))])
    maps = (dict(enumerate(pages)), rows_of(plan), RANKS)
    refs = references(cut, plan, maps, frozenset(), ({"f:x": (_lane(pins),)}, conductors))
    assert [tuple(e.pin.sym for e in r.ends if e.pin) for r in refs] == tagged
    facts = Facts(far_ends=(*conductors, *((b, a) for a, b in conductors)), groups=conductors)
    problem = PlacementProblem(AREA, tuple(side(p.sym, 100, 100) for p in by_name.values()), (net("x", *(f"{p}.p" for p in pins.split())),), facts)
    where = {p: pages[int(p[1])] for p in pins.split()}
    sheets = tuple(PagePlan(n, (RowPlan(tuple(p for p in where if where[p] == n), ()),), ()) for n in sorted(set(pages)))
    acc = account(problem, FlowGraph((), (), (), (), ()), where, refs, sheets)
    joined = [{e.pin for e in r.ends} for r in refs] + [set(pair) for _, pair in acc.unjoined] + [set(pair) for pair in acc.ink]
    assert all(any({a, b} <= j for j in joined) for a, b in conductors)
