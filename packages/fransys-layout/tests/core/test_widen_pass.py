"""Stage 7 widen: the gap takes the wanted demand, the page is cut again, the references follow."""

from __future__ import annotations

import importlib
from dataclasses import replace
from itertools import count, pairwise

import pytest

from fransys_layout.core import Annex, Box, PlacementProblem, Placements, Size, Spot
from fransys_layout.core.cut_measured import Measured
from fransys_layout.core.errors import CoreError
from fransys_layout.core.flow_values import BlockList, FlowGraph
from fransys_layout.core.geometry import marker_box
from fransys_layout.core.hangings import hung_keeps
from fransys_layout.core.occupancy import cells_between
from fransys_layout.core.outputs import Demand, Refused, Routes, RowMeasure
from fransys_layout.core.route_fixed import Laid, fixed_wires
from fransys_layout.core.route_loop import routed
from fransys_layout.core.row_measure import row_measures
from fransys_layout.core.text_markers import placed_marks
from fransys_layout.core.values import Finding, PinRef, RefKind, RowTerm
from fransys_layout.core.widen import Round, _culprit, measured_of, overflows, widen
from fransys_layout.core.widen_rounds import digits_of, tagged_by

from .conftest import MARKERS, TAGS
from .pipeline_fixtures import cut_of, placed_from, routed_from, widened_of
from .route_fixtures import two_links_one_gap
from .solve_fixtures import ring_beside_a_tall_chain
from .test_widen import PLAIN, fan_legs, three_columns
from .text_fixtures import PLANTS
from .widen_fixtures import overflowing_row

# the name `widen` in core is the function, so the module comes by name
widen_module = importlib.import_module("fransys_layout.core.widen")
loop_module = importlib.import_module("fransys_layout.core.route_loop")
OPTS = replace(PLAIN, marker_boxes=frozendict(MARKERS), **TAGS)
GRID = OPTS.wiring_grid


def run(prob: PlacementProblem, demand: int = 0, gap: int = 1):
    """Stages 1 to 6, the wanted demand of one gap planted as 2 links' worth, then widen."""
    cut = cut_of(prob, OPTS)
    placement = placed_from(cut, prob, OPTS)
    routes = routed_from(cut, prob, OPTS)
    if demand:
        gid = placement.pages[0].gaps[gap].id
        page = replace(routes.pages[0], demand=(Demand(gid, demand),))
        routes = replace(routes, pages=(page, *routes.pages[1:]))
    rnd = Round((), (), routes, ())
    cut2, placement2, rnd2, _, over, _ = widen(cut, placement, rnd, prob, OPTS)
    return (cut, placement, rnd), (cut2, placement2, rnd2, over)


def test_a_widened_row_that_no_longer_fits_puts_the_third_column_on_a_new_row() -> None:
    prob = replace(three_columns(), area=Size(96, 854))
    (_, before, _), (cut2, after, _, found) = run(prob, demand=2)
    assert [len(p.rows) for p in before.pages] == [1]
    assert [len(p.rows) for p in after.pages] == [2]
    assert [p.columns for p in cut2.spec.pages[0].rows] == [("c:a0", "c:b0"), ("c:c0",)]
    assert found == ()


def test_a_page_too_short_for_the_widened_block_gets_a_second_page() -> None:
    prob = replace(three_columns(), area=Size(96, 128))
    (_, before, _), (_, after, _, found) = run(prob, demand=2)
    assert (len(before.pages), len(after.pages)) == (1, 2)
    assert found == ()


def test_the_re_mark_passes_the_marker_boxes_of_the_re_cut_to_the_router(monkeypatch) -> None:
    prob = replace(fan_legs(), area=Size(184, 120))  # a row end holds a 56 G arrow reserve (R1362): 120 high holds the tag and the copy
    seen: list[tuple[int, tuple[Box, ...]]] = []
    real = loop_module.route_pages

    def spy(placement, cut, problem, options, laid):
        seen.append((placement.pages[0].page, tuple(k.box for k in laid.keeps)))
        return real(placement, cut, problem, options, laid)

    monkeypatch.setattr(loop_module, "route_pages", spy)
    _, (cut2, after, _, found) = run(prob, demand=2, gap=0)
    markers = placed_marks(cut2, after, prob, OPTS, fixed_wires(after, cut2, prob, OPTS))[0]
    want = {p.page: (*(marker_box(m, OPTS) for m in markers if m.page == p.page), *(k.box for k in hung_keeps(p.hangings))) for p in after.pages}
    assert markers
    assert len(after.pages) == 2
    assert found == ()
    assert dict(seen[-2:]) == want


def test_a_page_over_its_room_gets_page_overflow_naming_page_overflow_and_fix() -> None:
    prob = overflowing_row()
    _, (cut2, after, _, found) = run(prob)
    assert [f.code for f in found] == ["PAGE_OVERFLOW"]
    assert found[0].page == 1
    assert found[0].subject == cut2.blocks.blocks[0].id
    assert "5 G wide" in found[0].text
    assert "the page is over by" in found[0].text
    assert (found[0].unit, found[0].row) == (prob.unit or None, 0)
    assert len(after.pages) == 1


def test_a_measured_row_gives_the_figures_and_the_culprit_the_finding_names() -> None:
    prob = overflowing_row()
    _, (cut2, after, _, found) = run(prob)
    rows = row_measures(after, cut2, prob, OPTS)
    wide = max(rows, key=lambda m: (m.width, m.row))
    assert (wide.width - (prob.area.w - 2 * OPTS.margin.w)) // 8 == int(found[0].text.partition(" G wide")[0].rpartition(" ")[2])
    assert (found[0].row, found[0].devices) == (wide.row, wide.devices)
    assert (wide.height, wide.width) == after.pages[0].rows[wide.row]
    assert wide.term == RowTerm.BODY


@pytest.mark.rule("PAGE-CUT")
def test_the_culprit_of_a_tall_page_is_the_row_of_the_tallest_term_reach_and_of_a_wide_page_the_widest() -> None:
    """R1940 (2): `_culprit` reads `row_term`'s reach, not the band height; the later row wins an equal reach."""
    rows = [RowMeasure(1, i, ("K1",), h, w, RowTerm.BODY, reach) for i, (h, w, reach) in enumerate([(90, 10, 40), (50, 30, 80), (60, 20, 80)])]
    assert _culprit(rows, tall=True) == 2
    assert _culprit(rows, tall=False) == 1
    assert _culprit([], tall=True) is None


def test_a_page_the_placement_gave_too_tall_is_cut_again_into_room() -> None:
    prob = three_columns()
    cut = cut_of(prob, OPTS)
    placement = placed_from(cut, prob, OPTS)
    page = replace(placement.pages[0], bands=((16, 5000),))
    tall = Placements((page,), placement.findings)
    routes = routed_from(cut, prob, OPTS)
    cut2, after, _, _, found, _ = widen(cut, tall, Round((), (), routes, ()), prob, OPTS)
    assert len(cut2.spec.pages[0].rows) > len(cut.spec.pages[0].rows)  # the recorded 4984 G window is refused: the rows split (R2000)
    assert overflows(after, cut2, prob, OPTS) == ()
    assert found == ()


def test_widen_returns_the_inputs_when_nothing_grew_and_nothing_overflows() -> None:
    prob = three_columns()
    (cut, placement, rnd), out = run(prob)
    assert (out[0], out[2], out[3]) == (cut, rnd, ())
    assert [p.placed for p in out[1].pages] == [p.placed for p in placement.pages]
    assert {g.tracks for p in out[1].pages for g in p.gaps} == {1}


def test_widen_twice_is_widen_once_on_the_planted_cases() -> None:
    for prob, demand in [(three_columns(), 2), (overflowing_row(), 0)]:
        _, once = run(prob, demand)
        again = widen(*once[:3], prob, OPTS)
        assert (*again[:3], again[4]) == once


def test_the_extent_of_a_fan_block_holds_its_trunk_and_lanes() -> None:
    prob = fan_legs()
    cut = cut_of(prob, OPTS)
    placement = placed_from(cut, prob, OPTS)
    routes = routed_from(cut, prob, OPTS)
    assert measured_of(cut, placement, routes, prob, OPTS).heights["fan:c:k1"] == 88


def test_a_block_and_column_wrapped_over_pages_keep_their_tallest_span_not_the_last_pages() -> None:
    prob = fan_legs()
    cut = cut_of(prob, OPTS)
    placement = placed_from(cut, prob, OPTS)
    routes = routed_from(cut, prob, OPTS)
    page = placement.pages[0]
    keys = {b.id for b in cut.blocks.blocks} | {c.id for c in cut.flow.columns}
    tall = replace(page, spans={k: (t, b + 40) if k in keys else (t, b) for k, (t, b) in page.spans.items()})
    wrapped = replace(placement, pages=(tall, page))  # the tallest page comes first, the last page is shorter
    two_cut = replace(cut, spec=replace(cut.spec, pages=(cut.spec.pages[0], cut.spec.pages[0])))
    one = measured_of(cut, placement, routes, prob, OPTS)
    two = measured_of(two_cut, wrapped, routes, prob, OPTS)
    assert two.heights["fan:c:k1"] == one.heights["fan:c:k1"] + 40
    assert any(two.columns[c.id] > one.columns[c.id] for c in cut.flow.columns)


def test_widened_of_runs_the_pipeline_to_stage_7() -> None:
    placement, routes, found = widened_of(three_columns(), OPTS)
    assert placement.pages
    assert routes.pages
    assert found == ()


def test_an_over_page_keeps_its_markers_and_a_cross_page_pair_both_ends() -> None:
    prob = PLANTS["page_wrapped_fan"]()
    cut = cut_of(prob, OPTS)
    placement = placed_from(cut, prob, OPTS)
    tall = Placements((placement.pages[0], replace(placement.pages[1], bands=((16, 5000),))), placement.findings)
    assert [f.page for f in overflows(tall, cut, prob, OPTS)] == [2]
    fixed = fixed_wires(tall, cut, prob, OPTS)
    assert sorted(m.page for m in placed_marks(cut, tall, prob, OPTS, fixed)[0]) == [1, 2]


def test_the_recut_keeps_reserved_a_leg_that_an_earlier_plan_stood(monkeypatch) -> None:
    """R1673: the arrows the re-cut reads hold the legs of the plan before and of the plan now, never only the plan now."""
    from fransys_layout.core.arrow_reserve import RowReserve

    plans = iter([{("b", "c1"): RowReserve(legs=(("f", 20),), tail=4)}, {("b", "c2"): RowReserve(legs=(("f", 20),), tail=4)}] * 8)
    monkeypatch.setattr(widen_module, "block_reserves", lambda *_: next(plans))
    seen = []
    real = widen_module._recut
    monkeypatch.setattr(widen_module, "_recut", lambda *a: (seen.append(a[4].arrows), real(*a))[1])
    run(three_columns(), demand=2)
    assert {col for _, col in seen[0]} == {"c1", "c2"}


@pytest.mark.rule("ROUTING")
def test_a_routed_wire_never_runs_through_a_hanging_the_placement_holds() -> None:
    """layout-0547: the hangings of `PagePlacement` are obstacles of stage 6b, so the wire that crossed the box goes round."""
    prob = two_links_one_gap()
    cut = cut_of(prob, OPTS)
    placement = placed_from(cut, prob, OPTS)
    standing = Laid((), fixed_wires(placement, cut, prob, OPTS))
    free = [w for w in routed(placement, cut, prob, OPTS, standing).pages[0].wires if w.kind == "routed"]
    (x0, y0), (x1, y1) = free[0].points[0], free[0].points[-1]
    left = -(-(min(x0, x1) + GRID) // GRID) * GRID  # the hanging stands on whole cells, as the keeps do (the pins sit off the grid)
    box = Box(left, min(y0, y1) - GRID, abs(x1 - x0) // 2 // GRID * GRID, abs(y1 - y0) + 2 * GRID)
    held = replace(placement, pages=(replace(placement.pages[0], hangings={"HOLDER": (box,)}), *placement.pages[1:]))
    wires = [w for w in routed(held, cut, prob, OPTS, standing).pages[0].wires if w.kind == "routed"]
    inside = {(i, j) for i in range(box.x // GRID, (box.x + box.w) // GRID + 1) for j in range(box.y // GRID, (box.y + box.h) // GRID + 1)}
    assert {c for w in free for a, b in pairwise(w.points) for c in cells_between(a, b, GRID)} & inside
    assert not {c for w in wires for a, b in pairwise(w.points) for c in cells_between(a, b, GRID)} & inside


def test_the_recut_returns_the_least_excess_attempt_the_latest_among_equals(monkeypatch) -> None:
    """R1714: attempts of excess 9, 5, 5, 142 return the third, never the last iterate; the repeat of a cut ends the loop."""
    attempts = iter([(f"cut{i}", f"placed{i}") for i in range(4)] + [("cut3", "placed4")])
    excess = {"placed0": 9, "placed1": 5, "placed2": 5, "placed3": 142}
    monkeypatch.setattr(widen_module, "_attempt", lambda *_: next(attempts))
    monkeypatch.setattr(widen_module, "_excess", lambda placed, *_: (excess[placed], 1))  # width over: the loop goes on
    monkeypatch.setattr(widen_module, "_spans_of", lambda *_: None)
    monkeypatch.setattr(widen_module, "_lanes", lambda lanes, *_: lanes)  # no lane to add: the repeat of cut3 ends the loop
    assert widen_module._recut(BlockList(()), FlowGraph((), (), (), (), ()), three_columns(), OPTS, Measured()) == ("cut2", "placed2")


def _planted(monkeypatch, excess: tuple[int, int]) -> list[int]:
    """`_recut` over endless fresh cuts of one `excess`; returns the list the attempts are counted in."""
    made: list[int] = []
    monkeypatch.setattr(widen_module, "_attempt", lambda *_: (made.append(1), (f"cut{len(made)}", f"placed{len(made)}"))[1])
    monkeypatch.setattr(widen_module, "_excess", lambda *_: excess)
    monkeypatch.setattr(widen_module, "_spans_of", lambda *_: None)
    monkeypatch.setattr(widen_module, "_lanes", lambda lanes, *_: lanes)
    return made


def test_a_height_only_recut_that_never_converges_stops_at_the_cap(monkeypatch) -> None:
    """R4238: a re-cut whose every attempt is new and over by 50 in height makes `recut_limit` attempts, and the last of them stands."""
    made = _planted(monkeypatch, (50, 0))
    got = widen_module._recut(BlockList(()), FlowGraph((), (), (), (), ()), three_columns(), OPTS, Measured())
    assert len(made) == OPTS.recut_limit == 10
    assert got == ("cut10", "placed10")


def test_a_width_only_recut_that_lowers_no_width_ends_at_its_second_attempt(monkeypatch) -> None:
    """R4243: a re-cut that stays over by 552 in width alone ends at the first attempt that lowers nothing; the latest of the equals stands."""
    made = _planted(monkeypatch, (0, 552))
    assert widen_module._recut(BlockList(()), FlowGraph((), (), (), (), ()), three_columns(), OPTS, Measured()) == ("cut2", "placed2")
    assert len(made) == 2


def _wide_prob() -> PlacementProblem:
    """`three_columns` with one annex at each of 1, 2 and 3 digits of a where-text page number (R1883), each a wider box."""
    prob = three_columns()
    sets = [
        tuple(Annex(s.id, Size(8 * k, 8), None, frozendict({"R0": (Spot("TR", "TR", 0, 0, "down"),)}), Size(8, 8 * k)) for s in prob.symbols)
        for k in (1, 2, 3)
    ]
    return replace(prob, annexes=sets[0], wider=tuple(sets[1:]))


def _pages_of(prob: PlacementProblem, count: int) -> Placements:
    placement = placed_from(cut_of(prob, OPTS), prob, OPTS)
    return replace(placement, pages=placement.pages * count)


def test_the_annexes_follow_the_digits_of_the_page_count_and_the_digits_only_rise() -> None:
    prob = _wide_prob()
    one, risen, _ = digits_of(_pages_of(prob, 9), prob, 0)
    assert (one is prob, risen) == (True, 0)
    two, risen, _ = digits_of(_pages_of(prob, 10), prob, risen)
    assert (two.annexes, risen) == (prob.wider[0], 1)
    back, risen, _ = digits_of(_pages_of(prob, 2), two, risen)  # fewer pages leave the 2-digit annexes
    assert (back is two, risen) == (True, 1)
    capped, risen, _ = digits_of(_pages_of(prob, 1000), two, risen)  # 4 digits: only 3 are held
    assert (capped.annexes, risen) == (prob.wider[1], 2)


def test_a_round_whose_page_count_needs_more_digits_routes_again_with_the_wider_annexes(monkeypatch) -> None:
    monkeypatch.setattr(widen_module, "_widened", lambda cut, placement, *_: (cut, placement, ()))  # the padded pages are no cut's
    prob = _wide_prob()
    cut = cut_of(prob, OPTS)
    placement = _pages_of(prob, 10)
    rnd = Round((), (), routed_from(cut, prob, OPTS), ())
    _, _, _, problem, _, _ = widen(cut, placement, rnd, prob, OPTS)
    assert problem.annexes == prob.wider[0]
    _, _, _, same, _, _ = widen(cut, _pages_of(prob, 1), rnd, prob, OPTS)
    assert same.annexes == prob.annexes


def _grants_for(monkeypatch, rounds: int) -> int:
    """`widen` over a problem that grants new room for `rounds` passes and then nothing; the passes it ran (R1967)."""
    prob = three_columns()
    cut = cut_of(prob, OPTS)
    placement = placed_from(cut, prob, OPTS)
    rnd = Round((), (), routed_from(cut, prob, OPTS), ())
    ran: list[int] = []
    monkeypatch.setattr(widen_module, "roomed", lambda p, _asked, _step, _room: replace(p) if len(ran) < rounds else p)
    monkeypatch.setattr(widen_module, "_widened", lambda c, pl, *_: (ran.append(1), (c, pl, ()))[1])
    monkeypatch.setattr(widen_module, "route_round", lambda *_: rnd)
    widen(cut, placement, rnd, prob, OPTS)
    return len(ran)


@pytest.mark.parametrize("rounds", [2, 5, 9])
def test_widen_runs_while_a_round_grants_new_room_however_many_rounds_that_takes(monkeypatch, rounds: int) -> None:
    """R1967: bank:71 at salt d needs 5 passes; a cap of 3 left K9's tag marker unplaced."""
    assert _grants_for(monkeypatch, rounds) == rounds


def test_widen_stops_at_the_first_round_that_grants_nothing_new(monkeypatch) -> None:
    assert _grants_for(monkeypatch, 0) == 0


def test_a_lost_link_already_tagged_is_no_new_grant() -> None:
    """R1967: the loop ends only when a round hands nothing new, so a loss met again is not tagged twice."""
    prob = three_columns()
    net = prob.nets[0]
    ends = (net.pins[0], net.pins[1])
    once = tagged_by(prob, [Refused(net.id, ends), Refused(net.id, ends)])
    assert once.nets[0].tagged == (ends,)
    assert tagged_by(once, [Refused(net.id, ends)]) is once
    held = tagged_by(prob, [], legless=[net.pins[0], net.pins[0]])  # MARKER-FREE-SIDE (R3472): a pin that stood no leg
    assert held.nets[0].legless == (net.pins[0],)
    assert tagged_by(held, [], legless=[net.pins[0]]) is held


@pytest.mark.timeout(30)
def test_a_dedupe_that_grants_the_same_ask_again_raises_core_error_not_a_hang(monkeypatch) -> None:
    """R1981: past `widen_rounds_limit` passes the loop raises, naming the rounds and the unmet asks."""
    prob = three_columns()
    cut = cut_of(prob, OPTS)
    placement = placed_from(cut, prob, OPTS)
    rnd = Round((), (), routed_from(cut, prob, OPTS), ())
    ask = Demand("", 0, 1, "c:a0", side="E")
    monkeypatch.setattr(widen_module, "asked_of", lambda *_: ([ask], {}))
    monkeypatch.setattr(widen_module, "roomed", lambda problem, *_: replace(problem))
    monkeypatch.setattr(widen_module, "_widened", lambda c, p, *_: (c, p, ()))
    monkeypatch.setattr(widen_module, "route_round", lambda *_: rnd)
    with pytest.raises(CoreError, match=r"after 4 rounds.*c:a0"):
        widen(cut, placement, rnd, prob, replace(OPTS, widen_rounds_limit=4))


def _blocked(routes: Routes, wide: int) -> Round:
    """A round whose one label stays blocked and asks for a rung `wide` wide, a new ask on each pass."""
    page = replace(routes.pages[0], needs=(Demand("", 0, owner="c:a0", box=Box(0, 0, wide, 8)),))
    return Round((), (), replace(routes, pages=(page, *routes.pages[1:])), ())


@pytest.mark.timeout(30)
@pytest.mark.parametrize("limit", [1, 4])
def test_a_label_blocked_after_every_recut_is_asked_for_exactly_label_recut_limit_recuts_not_a_core_error(monkeypatch, limit: int) -> None:
    """R2486: a label whose ask grows each pass is recut `label_recut_limit` times, then asked for no more and the loop settles."""
    prob = three_columns()
    cut = cut_of(prob, OPTS)
    placement = placed_from(cut, prob, OPTS)
    routes = routed_from(cut, prob, OPTS)
    wide = count(9)
    monkeypatch.setattr(widen_module, "roomed", lambda problem, needs, *_: replace(problem) if needs else problem)
    monkeypatch.setattr(widen_module, "_widened", lambda c, p, *_: (c, p, ()))
    monkeypatch.setattr(widen_module, "route_round", lambda *_: _blocked(routes, next(wide)))
    *_, rnd, _, _, _ = widen(cut, placement, _blocked(routes, 8), prob, replace(OPTS, label_recut_limit=limit))
    assert next(wide) - 9 == limit
    assert rnd.routes.pages[0].needs[0].owner == "c:a0"  # still blocked: the finding of the final round names it


def test_an_unjoined_pair_comes_back_as_a_tagged_net_and_the_cut_plans_its_tag() -> None:
    """layout-0634: a pair the ledger leaves apart is handed to the cut by `tagged_by`; `across` plans it as a tag pair."""
    prob = ring_beside_a_tall_chain()
    pair = (PinRef("lamp", "s"), PinRef("a", "n"))
    cut = cut_of(prob, OPTS)
    cut = replace(cut, spec=replace(cut.spec, unjoined=(("n1", pair),)))
    rnd = loop_module.route_round(cut, placed_from(cut, prob, OPTS), prob, OPTS)
    again = tagged_by(prob, rnd.lost, rnd.apart)
    assert [n.apart for n in again.nets if n.id == "n1"] == [(pair,)]
    assert any({e.pin for e in r.ends} == set(pair) for r in cut_of(again, OPTS).spec.reference_plan if r.kind is RefKind.TAG)


def _over_on(monkeypatch, passes: set[int]) -> list[int]:
    """`_widened` reads a page over on the passes numbered in `passes` (a card that fits with one arrow end and not with two), else as it is."""
    real = widen_module._widened
    calls: list[int] = []

    def widened(*args):
        calls.append(len(calls) + 1)
        cut, placement, over = real(*args)
        return cut, placement, (Finding("PAGE_OVERFLOW", "over", 1, None, None, 0, ()),) if calls[-1] in passes else over

    monkeypatch.setattr(widen_module, "_widened", widened)
    return calls


@pytest.mark.rule("PAGE")
def test_widen_runs_again_while_a_page_is_over_and_ends_when_the_next_pass_fits(monkeypatch) -> None:
    """layout-0661: a quiet pass over a page is not the end; the next pass, now with the arrow ends it placed, clears the finding."""
    calls = _over_on(monkeypatch, {1})
    _, (_, _, _, found) = run(three_columns(), demand=2)
    assert found == ()
    assert len(calls) >= 2


@pytest.mark.timeout(30)
@pytest.mark.parametrize("rounds", [1, 3])
def test_a_marker_only_problem_on_an_overflowing_page_is_never_given_up_while_widening_can_grow(monkeypatch, rounds: int) -> None:
    """R5049: a marker room that leaves the page over was a give-up (REFERENCE_UNPLACED, pair dropped); widen goes on while it grows, and ends."""
    prob = three_columns()
    cut = cut_of(prob, OPTS)
    placement = placed_from(cut, prob, OPTS)
    rnd = Round((), (), routed_from(cut, prob, OPTS), ())
    ran: list[int] = []
    over = Finding("PAGE_OVERFLOW", "over", 1, None, None, 0, ())
    ask = Demand("", 0, 16, "c:a0", side="N")
    monkeypatch.setattr(widen_module, "_marker_room", lambda p, *_: (replace(p), [ask], {}) if len(ran) < rounds else (p, [], {}))
    monkeypatch.setattr(widen_module, "_widened", lambda c, pl, *_: (ran.append(1), (c, pl, (over,)))[1])
    monkeypatch.setattr(widen_module, "route_round", lambda *_: rnd)
    widen(cut, placement, rnd, prob, OPTS)
    assert len(ran) == rounds + 1


def test_a_blocked_labels_gap_is_widened_first_and_cut_without_it_when_the_page_no_longer_fits(monkeypatch) -> None:
    prob = three_columns()
    cut = cut_of(prob, OPTS)
    placement = placed_from(cut, prob, OPTS)
    routes = routed_from(cut, prob, OPTS)
    page = replace(routes.pages[0], demand=(Demand("g", 1),), needs=(Demand("g", 3),))  # the label asks 3 lanes, a wire 1
    env = (prob, OPTS, {})
    tried: list[int] = []
    over = Finding("PAGE_OVERFLOW", "over", 1, None, None, 0, ())
    answers: list[tuple[Finding, ...] | None] = []

    def widen_to(c, p, r, _env):
        tried.append(r.pages[0].demand[0].tracks)
        if answers[0] is None and tried[-1] == 3:
            answers.pop(0)
            msg = "no pitch"
            raise CoreError(msg)
        return c, p

    monkeypatch.setattr(widen_module, "_widen_to", widen_to)
    monkeypatch.setattr(widen_module, "overflows", lambda *_: answers.pop(0))
    routes = replace(routes, pages=(page, *routes.pages[1:]))
    for said, want in (([()], [3]), ([(over,), ()], [3, 1]), ([None, ()], [3, 1])):  # fits; over; no pitch
        tried.clear()
        answers[:] = said
        assert widen_module._widened(cut, placement, routes, env)[2] == ()
        assert tried == want


@pytest.mark.rule("MEASURED")
@pytest.mark.rule("ROOM-BEFORE-OVERLAP")
@pytest.mark.parametrize(
    "case",
    [
        pytest.param(
            test_a_blocked_labels_gap_is_widened_first_and_cut_without_it_when_the_page_no_longer_fits,
            marks=pytest.mark.rule("WIDEN-FLOORED"),
            id="WIDEN-FLOORED",
        ),
        pytest.param(
            test_a_round_whose_page_count_needs_more_digits_routes_again_with_the_wider_annexes,
            marks=pytest.mark.rule("OPTION-FIELDS"),
            id="OPTION-FIELDS",
        ),
    ],
)
def test_widening_options(case, monkeypatch) -> None:
    """Class test of WIDEN-FLOORED and OPTION-FIELDS: a blocked label widens its gap; more page digits route again."""
    case(monkeypatch)
