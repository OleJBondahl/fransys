"""Trunk levels: overlapping trunks of one row, whatever their side, take distinct levels; nine take one order however ids read."""

from __future__ import annotations

import pytest
from options_fixtures import core_options

from fransys_layout.core.constraints import Graph
from fransys_layout.core.place_levels import EXACT_LIMIT, Span, trunk_levels
from fransys_layout.core.place_trunk import trunk_node

# (fan, x0, x1, driver xs, leg xs): nine trunks overlapping in a chain; f10 sorts before f2 as text.
TRUNKS = (
    ("f2", 82, 474, (), (410,)),
    ("f3", 12, 180, (36, 100), (20, 140)),
    ("f4", 54, 213, (), (158,)),
    ("f5", 17, 228, (), (25, 121)),
    ("f6", 144, 325, (), (288, 304)),
    ("f7", 15, 312, (39, 215), ()),
    ("f8", 11, 303, (), (219,)),
    ("f9", 36, 324, (), (188, 316)),
    ("f10", 174, 370, (), (318, 334)),
)


def levels(spelled: dict[str, str]) -> list[str]:
    """The fans from the top level down, spelled as `spelled` says."""
    spans = [Span(spelled[f], 0, a, b, 1, "S", 8, d, leg) for f, a, b, d, leg in TRUNKS]
    g = Graph()
    for s in spans:
        g.add(trunk_node(s.fan, 0))
    trunk_levels(
        g,
        spans,
        core_options(),
    )
    y = g.solve()
    assert y is not None
    return sorted((s.fan for s in spans), key=lambda f: y[trunk_node(f, 0)])


@pytest.mark.parametrize("form", ["{}", "T{:04d}"])
def test_nine_overlapping_trunks_do_not_depend_on_how_fan_ids_are_spelled(form: str) -> None:
    assert len(TRUNKS) == 9 > EXACT_LIMIT  # the greedy order runs: it inserts leftmost first, never by fan id
    spelled = {t[0]: form.format(n) for n, t in enumerate(sorted(TRUNKS, key=lambda t: -t[1]), 1)}  # rightmost first, against the insertion order
    same = {f: f for f, *_ in TRUNKS}
    assert levels(spelled) == [spelled[f] for f in levels(same)]


def test_two_fans_of_one_row_on_different_sides_never_share_a_y_where_their_spans_overlap() -> None:
    spans = [Span("a", 0, 0, 100, 1, "above", 8, (), (0, 100)), Span("b", 0, 50, 150, 1, "below", 8, (50, 150), ())]
    g = Graph()
    for s in spans:
        g.add(trunk_node(s.fan, 0))
    trunk_levels(g, spans, core_options())
    y = g.solve()
    assert y is not None
    assert y[trunk_node("a", 0)] != y[trunk_node("b", 0)]


@pytest.mark.parametrize("lanes", [1, 3])
def test_a_trunk_stands_clear_of_the_marker_of_the_line_below_it(lanes: int) -> None:
    upper = Span("a", 0, 0, 100, lanes, "S", 8, (0, 100))
    lower = Span("b", 0, 50, 150, 1, "S", 8, (), (50, 150), above=16)
    g = Graph()
    for s in (upper, lower):
        g.add(trunk_node(s.fan, 0))
    trunk_levels(g, [upper, lower], core_options())
    y = g.solve()
    assert y is not None
    assert y[trunk_node("b", 0)] - y[trunk_node("a", 0)] == (lanes - 1) * 8 + 16  # from the upper line's last lane


def test_a_supply_trunk_stands_over_a_return_trunk_the_stacks_do_not_order() -> None:
    supply = Span("supply", 0, 0, 40, 1, "above", 4, drivers=(0,), legs=(10, 30))
    back = Span("return", 0, 5, 50, 1, "below", 4, drivers=(20, 50))
    g = Graph()
    trunk_levels(g, [supply, back], core_options())
    assert [(a, b) for a, b, _ in g.edges] == [(trunk_node("supply", 0), trunk_node("return", 0))]


@pytest.mark.parametrize(("sides", "stacks"), [("abab", ((1, 2), (3, 0))), ("bbaaabbb", ((2, 6), (5, 2), (6, 1)))])  # a ring; over EXACT_LIMIT
def test_stack_holds_win_over_side_holds(sides: str, stacks: tuple[tuple[int, int], ...]) -> None:
    spans = [Span(str(n), 0, n, 50 + n, 1, "above" if s == "a" else "below", 4) for n, s in enumerate(sides)]
    g = Graph()
    for a, b in stacks:
        g.after(trunk_node(str(a), 0), trunk_node(str(b), 0), 8)
    trunk_levels(g, spans, core_options())
    assert g.solve() is not None


def test_a_side_holds_no_trunk_it_does_not_overlap() -> None:
    spans = [Span("f", 0, 0, 10, 1, "below", 4), Span("m", 0, 5, 25, 1, "below", 4), Span("a", 0, 20, 30, 1, "above", 4)]
    g = Graph()
    g.after(trunk_node("m", 0), trunk_node("a", 0), 8)
    trunk_levels(g, spans, core_options())
    assert (trunk_node("f", 0), trunk_node("m", 0)) in [(a, b) for a, b, _ in g.edges]
