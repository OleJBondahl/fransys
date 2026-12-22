"""A refused link is drawn as a tag pair through the loop, and the ERROR gives way to an INFO (REFERENCE-PAIR).

layout-0314 drew a fallback tag pair for a refused link; R424 removed it; the loss-as-value loop
puts it back: the router's loss becomes a reference and WIRE_AS_REFERENCE names it.
"""

from __future__ import annotations

import importlib
from dataclasses import replace
from types import SimpleNamespace
from typing import Any

import pytest
from options_fixtures import core_options

from fransys_layout.core import PinRef
from fransys_layout.core.clearance import Keep, KeepKind
from fransys_layout.core.fallback import announced
from fransys_layout.core.flow_values import Attach, CrossLink
from fransys_layout.core.outputs import Refused
from fransys_layout.core.route_env import lost_key
from fransys_layout.core.solve import solve
from fransys_layout.core.topology import _tagged
from fransys_layout.core.values import Box, Ref, RefEnd, RefKind

from .conftest import MARKERS
from .pipeline_fixtures import cut_of, placed_from
from .solve_fixtures import ring_beside_a_tall_chain

ENDS = (PinRef("b", "s"), PinRef("c", "n"))
widen_stage = importlib.import_module("fransys_layout.core.widen")
loop_stage = importlib.import_module("fransys_layout.core.route_loop")


def _refusing(monkeypatch, ends):
    """The router loses n3 in the first round, while no conductor is yet lost; later rounds route as they do."""
    real = loop_stage.route_pages

    def refuse(placement, cut, problem, options, laid):
        routes = real(placement, cut, problem, options, laid)
        handed = any(n.id == "n3" and ends in n.tagged for n in problem.nets)  # the router loses n3 once; round 2 routes what the cut leaves in page
        return routes if laid.lost or handed else replace(routes, failed=(*routes.failed, Refused("n3", ends)))

    monkeypatch.setattr(loop_stage, "route_pages", refuse)


OPTIONS = core_options(marker_boxes=MARKERS, flip_turn="R180", label_gap=8, parallel_pitch=48, driver_first=True, arrow_sides=("E", "W"))


def _solved():
    return solve(ring_beside_a_tall_chain(), OPTIONS)


def test_a_refused_link_gets_a_tag_pair_and_a_wire_as_reference_info(monkeypatch) -> None:
    _refusing(monkeypatch, ENDS)
    layout = _solved()
    (tag,) = [r for r in layout.references if r.net == "n3" and r.kind is RefKind.TAG]
    assert [e.pin for e in tag.ends] == [*ENDS]
    assert not [f for f in layout.findings if f.code == "REFERENCE_UNPLACED"]  # the cut planned the pair, so placement reserved its room
    assert [f.code for f in layout.findings if f.subject == "n3"].count("WIRE_AS_REFERENCE") == 1


def _rounds(monkeypatch, *, lose_first: bool) -> int:
    """How many rounds the loop runs when the router loses n3 in round 1 only, or loses nothing."""
    if lose_first:
        _refusing(monkeypatch, ENDS)
    rounds: list[int] = []
    stand = loop_stage._stand

    def counting(*args):
        rounds.append(len(args[-1]))
        return stand(*args)

    monkeypatch.setattr(loop_stage, "_stand", counting)
    prob = ring_beside_a_tall_chain()
    cut = cut_of(prob, OPTIONS)
    loop_stage.route_round(cut, placed_from(cut, prob, OPTIONS), prob, OPTIONS)
    return len(rounds)


def test_the_loop_stops_after_the_first_round_that_loses_nothing(monkeypatch) -> None:
    """R1245: one round when nothing is lost, two when only round 1 loses; the bound is route_fallback_rounds, never reached."""
    assert _rounds(monkeypatch, lose_first=False) == 1
    assert _rounds(monkeypatch, lose_first=True) == 2


def test_a_lost_link_of_three_ends_gets_a_reference_at_each_end(monkeypatch) -> None:
    ends = (ENDS[0], PinRef("s", "s"), ENDS[1])
    _refusing(monkeypatch, ends)
    (tag,) = [r for r in _solved().references if r.net == "n3" and r.kind is RefKind.TAG]
    assert [e.pin for e in tag.ends] == list(ends)


def test_a_reference_made_for_a_wire_lost_in_round_one_is_placed_before_round_two(monkeypatch) -> None:
    """A21: round 2's markers are placed from a plan that holds round 1's loss; round 1's plan does not."""
    _refusing(monkeypatch, (PinRef("b", "s"), PinRef("c", "n")))
    plans: list[set[str]] = []
    real = loop_stage.placed_marks

    def spy(cut, *args):
        plans.append({r.net for r in cut.spec.reference_plan if r.kind is RefKind.TAG})
        return real(cut, *args)

    monkeypatch.setattr(loop_stage, "placed_marks", spy)
    prob = ring_beside_a_tall_chain()
    cut = cut_of(prob, OPTIONS)
    loop_stage.route_round(cut, placed_from(cut, prob, OPTIONS), prob, OPTIONS)
    assert "n3" not in plans[0]
    assert "n3" in plans[1]


def test_widen_hands_a_lost_link_to_the_cut_as_tagged_and_the_next_round_loses_nothing(monkeypatch) -> None:
    """layout-0508: Net.tagged holds the lost pins, the re-cut flags the link as a tag pair (R1727), the next loop's lost map is empty."""
    ends = (PinRef("b", "s"), PinRef("c", "n"))
    _refusing(monkeypatch, ends)
    prob = ring_beside_a_tall_chain()
    cut = cut_of(prob, OPTIONS)
    placement = placed_from(cut, prob, OPTIONS)
    first = loop_stage.route_round(cut, placement, prob, OPTIONS)
    assert [r.net for r in first.lost] == ["n3"]
    cut2, _, rnd2, prob2, _ = widen_stage.widen(cut, placement, first, prob, OPTIONS)
    assert [n.tagged for n in prob2.nets if n.id == "n3"] == [(ends,)]
    assert [ln.tagged for ln in cut2.flow.cross_links if ln.net == "n3" and {a.pin for a in ln.ends} >= set(ends)] == [True]
    assert rnd2.lost == ()


def test_a_lone_rest_end_of_a_split_net_keeps_its_wire_to_one_lost_end() -> None:
    """layout-0508 (R1506): the net a, b, c with (b, c) lost splits into the link b-c and the wire a-b, neither tagged (R1722); a is never dropped."""
    a, b, c = (PinRef(s, "p") for s in "abc")
    link = CrossLink("n", tuple(Attach(None, 0, 0, p, net="n") for p in (a, b, c)))
    problem: Any = SimpleNamespace(nets=(SimpleNamespace(id="n", tagged=((b, c),)),))
    out = _tagged((link,), problem)
    assert [(ln.tagged, [x.pin for x in ln.ends]) for ln in out] == [(False, [b, c]), (False, [a, b])]


def test_a_refused_carries_its_ends_by_construction() -> None:
    """LOOP-P6 ONE-DOOR (R2654): no Refused without ends reaches the loop or the fallback, so neither drops one silently."""
    with pytest.raises(TypeError):
        Refused("n")  # ty: ignore[missing-argument] the call under test: ends is required


@pytest.mark.rule("MARKER-FREE-SIDE")
def test_a_case_of_two_rounds_files_one_marker_stood_blocked_per_stood_marker(monkeypatch) -> None:
    """Only the last round's markers are reported: a wall under every slot stands each marker blocked in both rounds, and each is reported once."""
    _refusing(monkeypatch, ENDS)
    prob = ring_beside_a_tall_chain()
    wall = [Keep("", Box(x, y, 0, 0), KeepKind.PIN, "other") for x in range(0, prob.area.w, 8) for y in range(0, prob.area.h, 8)]
    monkeypatch.setattr("fransys_layout.core.text_markers.pin_keeps", lambda _env: {1: wall})
    rounds: list[int] = []
    real = loop_stage.placed_marks

    def spy(*args):
        rounds.append(1)
        return real(*args)

    monkeypatch.setattr(loop_stage, "placed_marks", spy)
    cut = cut_of(prob, OPTIONS)
    rnd = loop_stage.route_round(cut, placed_from(cut, prob, OPTIONS), prob, OPTIONS)
    stood = [f for f in rnd.missed if f.code == "REFERENCE_STOOD_BLOCKED"]
    assert len(rounds) == 2
    assert stood
    assert len(stood) == len(rnd.markers)
    assert len({(f.page, f.subject, f.text) for f in stood}) == len(stood)


def test_a_join_the_cut_leaves_apart_is_a_reference_but_not_announced_as_a_lost_path() -> None:
    """LOOP-P6 ONE-DOOR (R2654): an `unjoined` pair stands as a reference, and only a conductor the router lost is announced."""
    prob = ring_beside_a_tall_chain()
    pair = (PinRef("lamp", "s"), PinRef("a", "n"))
    cut = cut_of(prob, OPTIONS)
    cut = replace(cut, spec=replace(cut.spec, unjoined=(("n1", pair),)))
    rnd = loop_stage.route_round(cut, placed_from(cut, prob, OPTIONS), prob, OPTIONS)
    assert [{e.pin for e in r.ends} for r in rnd.refs] == [set(pair)]
    assert announced(rnd.refs, rnd.apart) == ()
    assert [f.code for f in announced(rnd.refs)] == ["WIRE_AS_REFERENCE"]  # a lost one, as before


def test_announced_drops_the_joins_by_key_not_by_position() -> None:
    """APART-BY-KEY (R5431): a join among the references is dropped wherever it stands in them."""
    pair = (PinRef("lamp", "s"), PinRef("a", "n"))
    join = Ref("n1", RefKind.TAG, tuple(RefEnd(1, None, p) for p in pair), 0)
    lost = Ref("n2", RefKind.TAG, (RefEnd(1, None, PinRef("b", "1")), RefEnd(1, None, PinRef("c", "1"))), 0)
    assert [f.subject for f in announced((join, lost), (Refused("n1", pair),))] == ["n2"]


def test_the_capped_round_stands_the_wires_it_loses(monkeypatch) -> None:
    """KI-1120: the router loses one more conductor each round; at `route_fallback_rounds` that last loss still gets its reference."""
    real = loop_stage.route_pages
    queue = [("n3", ENDS), ("n1", (PinRef("lamp", "s"), PinRef("a", "n")))]

    def refuse_one_more(placement, cut, problem, options, laid):
        routes = real(placement, cut, problem, options, laid)
        net, ends = next(((n, e) for n, e in queue if lost_key(n, e) not in laid.lost), (None, ()))
        return routes if net is None else replace(routes, failed=(*routes.failed, Refused(net, ends)))

    monkeypatch.setattr(loop_stage, "route_pages", refuse_one_more)
    prob = ring_beside_a_tall_chain()
    options = replace(OPTIONS, route_fallback_rounds=1)
    cut = cut_of(prob, options)
    last = loop_stage.route_round(cut, placed_from(cut, prob, options), prob, options)
    assert {"n3", "n1"} <= {r.net for r in last.refs}
    assert not last.routes.failed
