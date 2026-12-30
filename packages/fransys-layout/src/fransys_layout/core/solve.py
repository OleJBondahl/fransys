"""`solve`: the stages in the order of E11 (layout-0296); nothing drawn is placed after the core, and the core names no electrical word."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from .anchors import anchor_misses, reserved
from .blocks_card import passes_page
from .blocks_members import attached_boxes
from .cut_account_check import end_carriers, unaccounted
from .errors import NoPagePlanError
from .fallback import announced, handed
from .geometry import page_room
from .outline import widened
from .outputs import CoreLayout, Marker, Placements, Routes
from .place import place_pages
from .ref_kind import pin_led
from .route import route_page
from .route_labels import titled
from .route_loop import reseated, route_round
from .row_measure import row_measures
from .solve_steps import annotate, flags_sided, scored
from .topology import build_flow
from .topology_elements import netted_pins
from .topology_stand import settled
from .values import PinRef
from .where_wired import Opening, named_back, opening, prepared, where_wired
from .widen import measured_of, widen

if TYPE_CHECKING:
    from .cut_measured import Measured
    from .flow_values import BlockList, CutResult
    from .outputs import Refused
    from .route_loop import Round
    from .values import Options, PlacementProblem

__all__ = ("overfull_boxes", "solve")


def solve(problem: PlacementProblem, options: Options) -> CoreLayout:
    """`_hung`, laid again with each symbol whose row passes the page in its narrow view; a view once narrow stays (R2250)."""
    problem = settled(problem, options)
    # a symbol that alone passes the page starts narrow: no cut can make its row fit (R6647)
    slim = _wide_alone(problem, options)
    while True:
        laid = _narrowed(problem, slim)
        layout = named_back(_split(laid, options))
        more = _wide(layout, problem, options) - slim
        if not more:
            route_page.cache_clear()  # kept for one layout: no page input outlives its set (R6888)
            return replace(layout, narrow=slim)
        slim |= more


def _split(problem: PlacementProblem, options: Options) -> CoreLayout:
    """`problem` laid with its repeats; one that got a repeat is laid once more if the measured cut asks for others (R7106).

    The first split is read off an estimated cut, and it holds that cut's page break. The layout of fewer pages, then fewer torn conductors, stands.
    """
    split, opened = where_wired(problem, options)
    layout, measured = _hung(split, options, opened=opened)
    if measured is None or (again := where_wired(problem, options, measured))[0] == split:
        return layout
    try:  # from the measured cut: the estimated one may hold two repeats in one item
        other = _hung(again[0], options, measured, again[1])[0]
    except NoPagePlanError:  # its copies are for a cut the widened layout no longer makes (R7517): a try with no plan is no better
        return layout
    return other if (len(other.pages), _torn(other, problem)) < (len(layout.pages), _torn(layout, problem)) else layout


def _torn(layout: CoreLayout, problem: PlacementProblem) -> int:
    """The conductors of `problem` with their two symbols on no one page."""
    drawn = [{named_back(p.sym) for p in page.placed} for page in layout.placement.pages]
    return sum(not any({a.sym, b.sym} <= held for held in drawn) for a, b in problem.facts.far_ends)


def _wide(layout: CoreLayout, problem: PlacementProblem, options: Options) -> frozenset[str]:
    """The symbols with a narrow view that stand in a row wider than the page: the figure PAGE_OVERFLOW reads."""
    room = layout.area.w - 2 * options.margin.w
    over = {d for m in layout.rows if m.width > room for d in m.devices}
    return frozenset(s.id for s in problem.symbols if s.narrow is not None and s.id in over)


def _hung(
    problem: PlacementProblem, options: Options, measures: Measured | None = None, opened: Opening | None = None
) -> tuple[CoreLayout, Measured | None]:
    """The layout of `problem` with its `_solve` measures, laid again while an anchor is refused or a one-pin lead failed, and it gains (H12).

    A round holds the refused anchors not yet held (R6804), else all that miss. Only an anchor has a miss test. Kept only if no
    more conductors fail (R6497) and `_score` falls (R6524).
    """
    opened = opened or opening(reserved(problem, options.wiring_grid), options, measures)
    (best, measured), held = _solve(opened, options, measures), frozenset[tuple[str, str]]()
    gone = anchor_misses(best.placement, best.annotations.anchored, problem, options, best.annotations.markers)
    for _ in range(options.solve_rounds):
        refused = {(a.sym, a.pin) for a, hit in gone if set(hit) - {"marker"}} - held
        if not refused and not (gone and _score(best, gone)[0]):
            break
        held |= refused or {(a.sym, a.pin) for a, _ in gone}
        again, fresh = _solve(opening(reserved(problem, options.wiring_grid, held), options, measures), options, measures)
        after = anchor_misses(again.placement, again.annotations.anchored, problem, options, again.annotations.markers)
        worse = len(again.routes.failed) > len(best.routes.failed)
        if worse or _score(again, after) >= _score(best, gone):
            break
        best, measured, gone = again, fresh, after
    return best, measured


def _score(layout: CoreLayout, gone: tuple[tuple[object, list[str]], ...]) -> tuple[int, int, int]:
    """The one-pin leads of `layout` the router gave up on, the refused anchors of `gone`, and all of `gone`."""
    return sum(len(r.ends) == 1 for r in layout.routes.failed), sum(set(hit) != {"marker"} for _, hit in gone), len(gone)


def overfull_boxes(problem: PlacementProblem, options: Options) -> frozenset[str]:
    """The boxes whose card is wider than a page, read before a solve (WIDE-BOX-PARTS)."""
    held = prepared(_narrowed(problem, _wide_alone(problem, options)), options)
    flow = build_flow(held, options)
    on: dict[str, list[str]] = {}
    for column, box in attached_boxes(flow).items():
        on.setdefault(box, []).append(column)
    wide = {s.id for s in held.symbols if min(v.footprint.w for v in s.views.values()) > page_room(held.area, options).w}  # framed past its card
    met = {p.sym for pair in held.facts.touching if any(q.sym in wide for q in pair) for p in pair}  # a touching pair splits as one
    return frozenset(s.id for s in held.symbols if s.id in met or passes_page(s, on.get(s.id, ()), flow, held, options))


def _wide_alone(problem: PlacementProblem, options: Options) -> frozenset[str]:
    """The symbols with a narrow view that alone pass the page."""
    room = page_room(problem.area, options).w
    return frozenset(s.id for s in problem.symbols if s.narrow is not None and min(v.footprint.w for v in s.views.values()) > room)


def _narrowed(problem: PlacementProblem, slim: frozenset[str]) -> PlacementProblem:
    """`problem` with each symbol of `slim` in its narrow view."""
    return replace(problem, symbols=tuple(s.narrow if s.id in slim and s.narrow else s for s in problem.symbols)) if slim else problem


def _solve(opened: Opening, options: Options, measures: Measured | None) -> tuple[CoreLayout, Measured | None]:
    """Flow, blocks, order, cut, place, mark, route round the markers, widen, then text, score; and the measures when a symbol repeats.

    `widen` cuts, places, marks and routes again once; a frame then still with no room starts both again. Findings run in stage order.
    """
    flow = opened.flow
    while True:
        lists, cut, placement, rnd, rooted = _first_round(opened, options, measures)
        cut, placement, rnd, problem, over = widen(cut, placement, rnd, rooted, options)
        cramped = any(f.code == "OUTLINE_NO_ROOM" for f in placement.findings) and any(b.run for b in cut.blocks.blocks)
        # a roomless frame grows its members' room; when none grows, a pair fewer in each shared row (R7552)
        if (roomy := widened(problem, placement.findings, options)) is problem and (not cramped or rooted.tight >= len(rooted.facts.touching)):
            break
        opened = opening(replace(rooted, tight=rooted.tight + 1) if roomy is problem else roomy, options, measures, flow)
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
    )
    measured = measured_of(cut, placement, routes, problem, options) if problem.hints.apart else None
    return scored(titled(flags_sided(layout, problem, options), problem, options), problem, cut.flow), measured


def _first_round(opened: Opening, options: Options, measures: Measured | None) -> tuple[BlockList, CutResult, Placements, Round, PlacementProblem]:
    """Blocks to the first route round, again while a column off its card loses a wire (SPILL-BESIDE-CARD) or a frame has no room."""
    problem, flow, lists, cut = opened
    while True:
        placement = place_pages(cut, problem, options)
        rnd = route_round(cut, placement, problem, options)
        stranded = _stranded(cut, rnd.lost) - problem.stranded
        roomy = widened(problem, placement.findings, options)
        runs = {b.id for b in cut.blocks.blocks if b.run}  # here only a too-wide row of touching pairs opens tighter
        wide = any(f.code == "WIDER_THAN_PAGE" and f.subject in runs for f in placement.findings) and roomy.tight < len(roomy.facts.touching)
        if not stranded and roomy is problem and not wide:
            return lists, cut, placement, rnd, problem
        problem = replace(roomy, stranded=problem.stranded | stranded, tight=roomy.tight + wide)
        _, _, lists, cut = opening(problem, options, measures, flow)


def _stranded(cut: CutResult, lost: tuple[Refused, ...]) -> frozenset[PinRef]:
    """The box pins of the columns off their card whose wire to the pin was lost."""
    off = {c for b in cut.blocks.blocks if b.kind == "column" for c in b.columns}
    pins = {end.pin for c in cut.flow.columns if c.id in off for end in c.box_pins}
    return frozenset(pins & {p for r in lost for p in r.ends})


def _wired(
    problem: PlacementProblem, placement: Placements, routes: Routes, markers: tuple[Marker, ...]
) -> frozenset[tuple[tuple[int, PinRef], str]]:
    """Each pin a wire, a marker at its pin or an anchored lead reaches, by its page, with its net (the empty net for a lead alone, V1)."""
    nets = netted_pins(problem)
    reached = {*(p for r in routes.pages for piece in r.pieces for p in piece), *(m.end for m in markers if pin_led(m.kind, m.stand))}
    ends = {(r.page, w.net, xy) for r in routes.pages for w in r.wires for xy in (w.points[0], w.points[-1])}
    reached |= {
        ref
        for pg in placement.pages
        for p in pg.placed
        for q in p.pin_xy
        if (ref := PinRef(p.sym, q.pin)) in nets and (pg.page, nets[ref], (q.x, q.y)) in ends
    }
    on = {p.sym: pg.page for pg in placement.pages for p in pg.placed}
    return frozenset(
        {**{(on[a.pin.sym], a.pin): "" for a in problem.anchors}, **{(on[p.sym], p): n for p, n in nets.items() if p in reached}}.items()
    )
