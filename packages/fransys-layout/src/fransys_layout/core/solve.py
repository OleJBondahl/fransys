"""`solve`: the stages in the order of E11, from a problem to a CoreLayout (layout-0296)."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from .anchors import anchor_misses, reserved
from .blocks import assign_blocks
from .blocks_card import passes_page
from .blocks_members import attached_boxes
from .cut import cut_pages
from .cut_account_check import end_carriers, unaccounted
from .fallback import announced, handed
from .geometry import page_room
from .order import order_blocks
from .outline import framed, widened
from .outputs import CoreLayout, Marker, Placements, Routes
from .place import place_pages
from .route import route_page
from .route_labels import titled
from .route_loop import reseated, route_round
from .row_measure import row_measures
from .solve_steps import annotate, scored
from .topology import build_flow
from .topology_elements import netted_pins
from .values import PinRef
from .widen import HOST_KEYS, widen

if TYPE_CHECKING:
    from .flow_values import BlockList, CutResult, FlowGraph
    from .outputs import Refused
    from .route_loop import Round
    from .values import Options, PlacementProblem

__all__ = ("overfull_boxes", "solve")


def solve(problem: PlacementProblem, options: Options) -> CoreLayout:
    """`_hung`, laid again with each symbol whose row passes the page in its narrow view; a view once narrow stays (R2250)."""
    room = page_room(problem.area, options).w
    # a symbol that alone passes the page starts narrow: no cut can make its row fit (R6647)
    slim = frozenset(s.id for s in problem.symbols if s.narrow is not None and min(v.footprint.w for v in s.views.values()) > room)
    while True:
        laid = replace(problem, symbols=tuple(s.narrow if s.id in slim and s.narrow else s for s in problem.symbols)) if slim else problem
        layout = _hung(laid, options)
        more = _wide(layout, problem, options) - slim
        if not more:
            route_page.cache_clear()  # kept for one layout: no page input outlives its set (R6888)
            return replace(layout, narrow=slim)
        slim |= more


def _wide(layout: CoreLayout, problem: PlacementProblem, options: Options) -> frozenset[str]:
    """The symbols with a narrow view that stand in a row wider than the page: the figure PAGE_OVERFLOW reads."""
    room = layout.area.w - 2 * options.margin.w
    over = {d for m in layout.rows if m.width > room for d in m.devices}
    return frozenset(s.id for s in problem.symbols if s.narrow is not None and s.id in over)


def _hung(problem: PlacementProblem, options: Options) -> CoreLayout:
    """The layout of `problem`, laid again while an anchor is refused or a one-pin lead failed, and it gains (H12).

    A round holds the refused anchors not yet held (R6804), else all that miss. Only an anchor has a miss test. Kept only if no
    more conductors fail (R6497) and `_score` falls (R6524).
    """
    best, held = _solve(reserved(problem, options.wiring_grid), options), frozenset[tuple[str, str]]()
    gone = anchor_misses(best.placement, best.annotations.anchored, problem, options, best.annotations.markers)
    for _ in range(options.solve_rounds):
        refused = {(a.sym, a.pin) for a, hit in gone if set(hit) - {"marker"}} - held
        if not refused and not (gone and _score(best, gone)[0]):
            break
        held |= refused or {(a.sym, a.pin) for a, _ in gone}
        again = _solve(reserved(problem, options.wiring_grid, held), options)
        after = anchor_misses(again.placement, again.annotations.anchored, problem, options, again.annotations.markers)
        worse = len(again.routes.failed) > len(best.routes.failed)
        if worse or _score(again, after) >= _score(best, gone):
            break
        best, gone = again, after
    return best


def _score(layout: CoreLayout, gone: tuple[tuple[object, list[str]], ...]) -> tuple[int, int, int]:
    """The one-pin leads of `layout` the router gave up on, the refused anchors of `gone`, and all of `gone`."""
    return sum(len(r.ends) == 1 for r in layout.routes.failed), sum(set(hit) != {"marker"} for _, hit in gone), len(gone)


def overfull_boxes(problem: PlacementProblem, options: Options) -> frozenset[str]:
    """The boxes whose card is wider than a page, read before a solve (WIDE-BOX-PARTS)."""
    held = _prepared(problem, options)
    flow = build_flow(held, options)
    on: dict[str, list[str]] = {}
    for column, box in attached_boxes(flow).items():
        on.setdefault(box, []).append(column)
    return frozenset(s.id for s in held.symbols if passes_page(s, on.get(s.id, ()), flow, held, options))


def _prepared(problem: PlacementProblem, options: Options) -> PlacementProblem:
    """The problem the stages read: its anchors reserved and its outlines framed."""
    return framed(reserved(problem, options.wiring_grid), options)


def _solve(problem: PlacementProblem, options: Options) -> CoreLayout:
    """Flow, blocks, order, cut, place, mark, route round the markers, widen, then text, score.

    `widen` cuts, places, marks and routes again once. Findings run in stage order.
    """
    problem = _prepared(problem, options)
    flow = build_flow(problem, options)
    lists, cut, placement, rnd, problem = _first_round(problem, flow, options)
    cut, placement, rnd, problem, over, rise = widen(cut, placement, rnd, problem, options)
    markers, missed, routes = rnd.markers, rnd.missed, rnd.routes
    refused = {f.page for f in over}  # a page PAGE_OVERFLOW names keeps that refusal alone (KI-1684)
    notes = replace(annotate(placement, markers, problem, options), annexes=reseated(cut, placement, problem, options, rnd))
    found = (
        *flow.findings,
        *lists.findings,
        *cut.spec.findings,
        *placement.findings,
        *routes.findings,
        *over,
        *(f for f in (*unaccounted(cut, placement, rnd, problem), *missed) if f.page not in refused),
        *announced((*handed(cut, placement, problem, (*cut.spec.reference_plan, *rnd.refs)), *rnd.refs), rnd.apart),
    )
    layout = CoreLayout(
        problem.area,
        cut.spec.pages,
        placement,
        routes,
        notes,
        (*cut.spec.reference_plan, *rnd.refs),
        _wired(problem, placement, routes, markers),
        None,
        found,
        row_measures(placement, cut, problem, options),
        carriers=end_carriers(cut, placement, rnd, problem),
        rise=rise,
    )
    return scored(titled(layout, problem, options), problem, cut.flow)


def _first_round(problem: PlacementProblem, flow: FlowGraph, options: Options) -> tuple[BlockList, CutResult, Placements, Round, PlacementProblem]:
    """Blocks to the first route round, again while a column off its card loses a wire (SPILL-BESIDE-CARD) or a frame has no room."""
    while True:
        lists = order_blocks(assign_blocks(flow, problem, options), flow, options, problem.symbols, HOST_KEYS)
        cut = cut_pages(lists, flow, problem, options)
        placement = place_pages(cut, problem, options)
        rnd = route_round(cut, placement, problem, options)
        stranded = _stranded(cut, rnd.lost) - problem.stranded
        roomy = widened(problem, frozenset(f.subject for f in placement.findings if f.code == "OUTLINE_NO_ROOM"), options)
        if not stranded and roomy is problem:
            return lists, cut, placement, rnd, problem
        problem = replace(roomy, stranded=problem.stranded | stranded)


def _stranded(cut: CutResult, lost: tuple[Refused, ...]) -> frozenset[PinRef]:
    """The box pins of the columns off their card whose wire to the pin was lost."""
    off = {c for b in cut.blocks.blocks if b.kind == "column" for c in b.columns}
    pins = {end.pin for c in cut.flow.columns if c.id in off for end in c.box_pins}
    return frozenset(pins & {p for r in lost for p in r.ends})


def _wired(problem: PlacementProblem, placement: Placements, routes: Routes, markers: tuple[Marker, ...]) -> frozenset[tuple[PinRef, str]]:
    """Each pin a wire, a marker or an anchored lead reaches, with its net: an anchored lead alone gives the empty net (V1)."""
    nets = netted_pins(problem)
    reached = {*(p for r in routes.pages for piece in r.pieces for p in piece), *(m.end for m in markers)}
    ends = {(r.page, w.net, xy) for r in routes.pages for w in r.wires for xy in (w.points[0], w.points[-1])}
    reached |= {
        ref
        for pg in placement.pages
        for p in pg.placed
        for q in p.pin_xy
        if (ref := PinRef(p.sym, q.pin)) in nets and (pg.page, nets[ref], (q.x, q.y)) in ends
    }
    return frozenset({**{a.pin: "" for a in problem.anchors}, **{p: n for p, n in nets.items() if p in reached}}.items())
