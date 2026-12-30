"""Stage 6, route: route_pages(placement, cut, problem, options) -> Routes.

Per page: lane wires and joins, jogs nested by E6, trunks with drops, then cross-links by A*
(`negotiate`: soft rounds that price R391, a final check, a hard repair of what failed). Every conductor
no path was found for is a `Refused` the reference loop draws as a reference (REFERENCE-PAIR).
"""

from __future__ import annotations

from dataclasses import replace
from functools import lru_cache
from itertools import pairwise
from typing import TYPE_CHECKING

from .band import lane_offset
from .cable_names import named_labels
from .clearance import KeepKind
from .cut_pieces import joined, key
from .flow_values import CrossLink
from .geometry import row_of
from .jog_rows import taken_rows
from .junctions import page_junctions
from .occupancy import Occupancy
from .outputs import PageRoutes, Refused, Routes, Wire
from .route_counts import counts, demand
from .route_env import Drawn, hard_keeps, ink_parts, lost_key, pin_point, route_envs, wire_box, withheld
from .route_fixed import Fixed, Laid, fixed_page, fixed_wires
from .route_guard import guard, hand_rise
from .route_labels import page_labels, seated
from .route_leads import lead_wires
from .route_negotiate import Negotiated, negotiate
from .route_runs import alone_annexes, stand_runs
from .route_tree import mark_anchors, on_segment, tree
from .route_trunk import Line, arrow_taps
from .route_wires import join_wires, lane_wires, nest_jogs
from .row_extent import grid_out
from .score_wiring import bundles
from .values import Box, Finding

if TYPE_CHECKING:
    from collections.abc import Sequence
    from collections.abc import Set as AbstractSet

    from fransys_model.kernel import UnionFind

    from .annex_values import AnnexBox
    from .clearance import Keep
    from .flow_values import Attach, CutResult
    from .jog_rows import Taken
    from .outputs import Placements, StripRun
    from .route_env import Rise, RouteEnv
    from .values import Options, PinRef, PlacementProblem


def _taken(env: RouteEnv, laid: Drawn) -> tuple[Taken, ...]:
    """The rows a jog bend must not land on: trunk lane lines, laid runs and wire ends (R428)."""
    lines = [(t.y + (lane_offset(k, t.step) if env.fans[t.fan].bundled else 0), t.x0, t.x1) for t in env.trunks for k in range(t.lanes)]
    return (*lines, *_wire_rows(laid.wires))


def _wire_rows(wires: Sequence[Wire]) -> tuple[Taken, ...]:
    """The rows these wires' runs and ends hold."""
    ends = [(w.points[i][1], w.points[i][0], w.points[i][0]) for w in wires for i in (0, -1)]
    return (*taken_rows([s for w in wires for s in pairwise(w.points)]), *ends)


def _fixed_wires(env: RouteEnv, fixed: Fixed) -> Drawn:
    """Lane wires, joins and nested jogs of one page, between its leads and its trunks (stage 6a's)."""
    out = leads = lead_wires(env)
    for col in env.columns:
        out += lane_wires(env, col) + join_wires(env, col)
    jogs = tuple(j for j in out.jogs if lost_key(j.net, j.ends) not in env.lost)
    nets = {j.net for j in jogs}
    mine = [w for w in leads.wires if w.net in nets]  # a lead's row is free for jogs of its own net only
    rows = replace(out, wires=tuple(w for w in out.wires if w not in mine))
    taken = (*_taken(env, rows), *((t[0], t[1], t[2], w.net) for w in mine for t in _wire_rows((w,))))
    nested = nest_jogs(env, jogs, taken, hard_keeps(env))
    out = Drawn(out.wires + nested.wires, (), out.findings + nested.findings, out.rises, out.lost + nested.lost)
    return out + fixed.trunks


def _cells(extent: int, room: int | None, step: int, spare: int) -> int:
    """Grid cells along one axis: the content box `room` the caller passes, else extent and spare.

    The box is the bound, not the drawn extent (R424); layout-0334: what stands past it keeps
    the cells it needs.
    """
    if room is None:
        return extent // step + spare
    return max(room // step + 1, extent // step + 1)


def _admit_port(grid: Occupancy, port: tuple[int, int], owner: str, net: str) -> None:
    """The owner's wire of `net` may enter the cell that holds its pin's real point (R-A).

    An off-grid pin is admitted at the cell holding its point, never skipped.
    """
    grid.admit((port[0] // grid.step, port[1] // grid.step), owner, net)


def _mark_edge_ring(grid: Occupancy) -> None:
    """A lane keeps one step inside the content box: the grid's outer ring is hard (PAGE)."""
    s, w, h = grid.step, grid.cols * grid.step, grid.rows * grid.step
    for edge in (Box(0, 0, w, s), Box(0, h - s, w, s), Box(0, 0, s, h), Box(w - s, 0, s, h)):
        grid.mark_box(edge)


def _mark_fixed(env: RouteEnv, grid: Occupancy) -> None:
    """Every symbol's wire box and obstacle box is hard; each owner is admitted at its pins' port cells."""
    _mark_edge_ring(grid)
    nets = {(r.sym, r.pin): n for n, refs in env.net_pins.items() for r in refs}
    for sym, p in env.placed.items():
        grid.mark_box(wire_box(p), edge="closed")
        for q in p.pin_xy:
            if (sym, q.pin) in nets:
                _admit_port(grid, (q.x, q.y), sym, nets[sym, q.pin])
    for k in env.obstacles:
        grid.mark_box(k.box, edge="closed")
        grid.price_rounding(k.box, grid_out(k.box, grid.step), env.options.bend_penalty)  # R7316: dear, not closed
        if k.port is not None and k.net is not None and k.kind is not KeepKind.MARKER:  # a passing wire stays out of the box
            _admit_port(grid, k.port, k.owner, k.net)
    for net, points in env.blocked_ends.items():  # the blocked foreign port ends no wire passes (R472)
        for point in points:
            grid.mark_end(net, point)


def _grid(env: RouteEnv, fixed: Sequence[Wire], texts: Sequence[Keep] = ()) -> Occupancy:
    """A map that holds every footprint, wire, label and pin of the page, so none indexes off it."""
    step = env.options.wiring_grid
    xs = [p.footprint.x + p.footprint.w for p in env.placed.values()]
    ys = [p.footprint.y + p.footprint.h for p in env.placed.values()]
    pts = [pt for w in fixed for pt in w.points]
    xs += [x for x, _ in pts] + [k.box.x + k.box.w for k in (*env.obstacles, *texts)]
    ys += [y for _, y in pts] + [k.box.y + k.box.h for k in (*env.obstacles, *texts)]
    area = env.area
    grid = Occupancy(
        _cells(max(xs, default=0), None if area is None else area.w, step, env.options.spare_cells),
        _cells(max(ys, default=0), None if area is None else area.h, step, env.options.spare_cells),
        step,
    )
    _mark_fixed(env, grid)
    for w in fixed:
        grid.mark_wire(w.net, w.points)
    grid.laid = tuple((w.net, w.points) for w in fixed if w.kind != "lead")
    for k in texts:  # a label's box, edges too: a wire along its edge is an OVERLAP (REF-AT-SPLIT)
        grid.mark_text(k.box)
    return grid


def _row_wrapped(env: RouteEnv) -> list[CrossLink]:
    """A fan with no trunk and no arrow whose attachments stand in different rows is a link."""
    trunked, piece = {t.fan for t in env.trunks}, joined(env.ink)
    out = []
    for fan in env.fans.values():
        net, ends = fan.nets[0], fan.attached
        pts = [pin_point(env, a.pin.sym, a.pin.pin) for a in ends]
        stubbed = net in env.referenced and len({piece.find(key(a.pin)) for a in ends}) == len(ends)  # no two ends joined by ink (layout-0634)
        if fan.bundled or fan.id in trunked or stubbed:
            continue
        if all(pts) and len({row_of(env.bands, p[1]) for p in pts if p}) > 1:
            out.append(CrossLink(net, ends))
    return out


def _drawn_partner(ink: UnionFind[str], net: str, end: Attach, drawn: Sequence[Attach]) -> Attach | None:
    """The first attach a trunk draws of `net` the ink joins to `end` on another symbol (a wire never joins two pins of one)."""
    return next((x for x in drawn if x.net == net and x.pin.sym != end.pin.sym and ink.find(key(end.pin)) == ink.find(key(x.pin))), None)


def _links_here(env: RouteEnv) -> list[CrossLink]:
    """Each net's link ends here that the cut's ink and a cell's through pins join, one wire per ink part (layout-0634).

    A tag pair joins its ends (layout-0440); a part already lost is withheld, its pins carry a reference (REFERENCE-PAIR).
    An end alone in its part, whose ink conductor reaches a pin a trunk draws, joins that pin: the trunk lacks the end.
    """
    ink = ink_parts(env)
    links = [*_row_wrapped(env), *(ln for ln in env.cross_links if not ln.tagged)]
    todo: list[CrossLink] = []
    trunked = {t.fan for t in env.trunks}
    drawn = [a for f in env.fans.values() if f.id in trunked for a in f.attached if a.pin.sym in env.placed]
    for net in dict.fromkeys(ln.net for ln in links):
        parts: dict[str, list[Attach]] = {}
        for a in dict.fromkeys(a for ln in links if ln.net == net for a in ln.ends if a.pin.sym in env.placed):
            parts.setdefault(ink.find(key(a.pin)), []).append(a)
        for ends in parts.values():
            if len(ends) == 1 and ends[0].pin not in {d.pin for d in drawn} and (x := _drawn_partner(ink, net, ends[0], drawn)):
                ends.append(x)
            if len(ends) > 1 and not _given_up(env, net, ends):
                todo.append(CrossLink(net, tuple(ends)))
    return _numbered(env, todo, {(a.net, a.pin) for a in drawn})


def _numbered(env: RouteEnv, todo: Sequence[CrossLink], held: AbstractSet[tuple[str, PinRef]]) -> list[CrossLink]:
    """`todo` with each wire's part: 0 on a pin of `held`, the ink of the trunk that draws it. Two that tie one trunk's rows are one (no loop)."""
    own = {ln for ln in todo if any((a.net, a.pin) in held for a in ln.ends)}
    for net in dict.fromkeys(n for t in env.trunks if t.row for n in env.fans[t.fan].nets):
        tied: list[CrossLink] = [ln for ln in todo if ln in own and ln.net == net]
        if len(tied) > 1:
            one = CrossLink(net, tuple(dict.fromkeys(a for ln in tied for a in ln.ends)))
            rest: list[CrossLink] = [ln for ln in todo if ln not in tied]
            todo = rest if _given_up(env, net, one.ends) else [one, *rest]
            own = {one, *own.difference(tied)}
    apart = [ln for ln in todo if ln not in own]
    inked = {ln.net for ln in own}
    numbers = {ln: (ln.net in inked) + sum(o.net == ln.net for o in apart[:k]) for k, ln in enumerate(apart)}
    return [replace(ln, part=numbers.get(ln, 0)) for ln in todo]


def _given_up(env: RouteEnv, net: str, ends: Sequence[Attach]) -> bool:
    """Whether one lost wire or tagged link of `net` holds all of `ends`: its star names them, so no wire joins them again."""
    pins = {a.pin for a in ends}
    tagged = ((ln.net, {a.pin for a in ln.ends}) for ln in env.cross_links if ln.tagged)
    return any(n == net and pins <= gone for n, gone in (*env.lost, *tagged))


def _bare_routes(env: RouteEnv, todo: Sequence[CrossLink]) -> list[tuple[Wire, ...]]:
    """Each link routed alone on footprints and obstacles only: the wires `demand` is read from."""
    bare = _grid(env, ())
    out: list[tuple[Wire, ...]] = []
    for link in todo:
        wires = tree(env, bare, link)
        bare.remove_net(link.net)
        if wires:
            out.append(wires)
    return out


def _lost(env: RouteEnv, drawn: Drawn, nego: Negotiated) -> list[Refused]:
    """A `Refused` for each rise and link no legal route was found for: a rise hands the pins of its trunk."""
    rises = [hand_rise(env, drawn, r) for r in nego.lost]
    links = [Refused(ln.net, tuple(a.pin for a in ln.ends)) for ln in nego.failed]
    return [*rises, *links]


def _span(env: RouteEnv, link: CrossLink) -> int:
    """The half-perimeter of the link's pins: the lay order, shortest first, ties as given."""
    xs, ys = zip(*(pt for a in link.ends if (pt := pin_point(env, a.pin.sym, a.pin.pin))), strict=True)
    return int(max(xs) - min(xs) + max(ys) - min(ys))


def _shorn(env: RouteEnv, wires: Sequence[Wire], rises: Sequence[Rise], risen: Sequence[Wire]) -> tuple[Wire, ...]:
    """A trunk ends at its outermost real tap: an end held only by a rise that met it short of its target falls back to the outermost tap left.

    A reference end on the trunk's lane counts as a tap where it stands.
    """
    aimed = {(r.net, r.target) for r in rises} - {(w.net, w.points[-1]) for w in risen}
    taps = [(o.net, x, y) for o in wires if o.kind != "trunk" for x, y in o.points]  # a reference end on a lane line is a tap at its x
    for tr in env.trunks:
        line = Line(fan := env.fans[tr.fan], tr, fan.id if fan.bundled else fan.nets[0])
        taps += [(line.member(j), x, line.y_of(j)) for j, x in arrow_taps(env, line)]
    out = []
    for w in wires:
        (x0, y), (x1, _) = w.points[0], w.points[-1]
        if w.kind != "trunk" and (w.net, w.points[-1]) in aimed:  # a routed leg's tail to the missed target falls back to its last tap
            hits = [
                (i, (x, ty))
                for i, (a, b) in enumerate(pairwise(w.points))
                for n, x, ty in taps
                if n == w.net and (x, ty) not in w.points and on_segment((x, ty), a, b)
            ]
            out.append(replace(w, points=(*w.points[: hits[-1][0] + 1], hits[-1][1])) if hits else w)
            continue
        stub = w.kind == "trunk" and bool({(w.net, w.points[0]), (w.net, w.points[-1])} & aimed)
        xs = [x for n, x, ty in taps if n == w.net and ty == y and x0 <= x <= x1] if stub else []
        out.append(replace(w, points=((min(xs), y), (max(xs), y))) if xs else w)
    return tuple(w for w in out if w.points[0] != w.points[-1])


# kept: a later round routes the same page again, 528 of 1056 routings and 569 of 1072 CPU s on a 30-page set (R6855)
@lru_cache(maxsize=1024)  # above one round's routings, or nothing hits
def route_page(env: RouteEnv, fixed: Fixed | None = None) -> PageResult:
    """One page's routes, the nets it gave up on, and its findings; `fixed` is stage 6a's, laid before the markers."""
    drawn = guard(env, _grid(env, ()), _fixed_wires(env, fixed or fixed_page(env)))
    labelled = page_labels(env, drawn.wires)
    todo = _links_here(env)
    todo = sorted(todo, key=lambda ln: _span(env, ln))
    nego = _negotiated(env, drawn, todo, labelled[1])
    routed = drawn.wires + nego.risen + tuple(w for ws in nego.routed for w in ws)
    env, (labels, _, unplaced, needs) = named_labels(env, routed, todo, labelled)  # a cable name gives way to a wire (R6912)
    lost = {lost_key(r.net, r.ends): r for r in (*drawn.lost, *_lost(env, drawn, nego))}
    wires = _shorn(env, routed, drawn.rises, nego.risen)
    bare = _bare_routes(env, todo)
    wanted = drawn.wires + nego.risen + tuple(w for ws in bare for w in ws)
    dots, pieces = page_junctions(env, wires)
    page = PageRoutes(env.page, wires, demand(wanted, env.gaps), counts(wires, bundles(env.fans.values())), dots, labels, needs, pieces)
    return page, tuple(lost.values()), (*drawn.findings, *unplaced)


PageResult = tuple[PageRoutes, tuple[Refused, ...], tuple[Finding, ...]]


def _negotiated(env: RouteEnv, drawn: Drawn, todo: Sequence[CrossLink], texts: Sequence[Keep]) -> Negotiated:
    """The links and rises routed round `texts`."""
    grid = _grid(env, drawn.wires, texts)
    for link in todo:
        mark_anchors(env, grid, link)
    return negotiate(env, grid, todo, drawn.rises)


def _laid_on(env: RouteEnv, problem: PlacementProblem, laid: Laid, runs: Sequence[StripRun]) -> RouteEnv:
    """The page env with its markers, its annexes and the labels the round before stood.

    The strip tags of its runs come last: a terminal's point takes the corner next to it, the strip tag the rung above.
    """
    tags, stood = stand_runs(problem, env.placed, runs)
    return replace(
        env,
        markers=tuple(m for m in laid.markers if m.page == env.page),
        cores=tuple((c, c.sizes[problem.unit]) for c in problem.cores),
        annexes=(*alone_annexes([a for a in problem.annexes if a.owner in env.placed], runs), *tags),
        runs=frozendict(stood),
        anchor_leads=tuple(w for w in laid.leads if w.page == env.page),
        labels=(laid.fixed or {}).get(env.page, Fixed(Drawn())).labels,
    )


def seat_page(at: tuple[Placements, Laid], cut: CutResult, problem: PlacementProblem, options: Options, routed: PageRoutes) -> tuple[AnnexBox, ...]:
    """The labels of the one page `at` holds, as `routed` left it, each one reading as another's moved (`seated`)."""
    placement, laid = at
    env = route_envs(placement, cut, problem, options, laid.keeps)[0]
    return seated(_laid_on(env, problem, laid, placement.pages[0].runs), routed.wires, routed.labels)


def route_pages(
    placement: Placements,
    cut: CutResult,
    problem: PlacementProblem,
    options: Options,
    laid: Laid | None = None,
) -> Routes:
    """Stage 6: the wires of every placed page, with demand and counts.

    `laid.keeps` are boxes no wire cell may enter but its owner's wires; `laid.fixed` is stage 6a's
    trunks, laid here when none is given.
    """
    laid = laid or Laid()
    fixed = fixed_wires(placement, cut, problem, options) if laid.fixed is None else laid.fixed
    envs = withheld(route_envs(placement, cut, problem, options, laid.keeps), laid.lost)
    runs = {p.page: p.runs for p in placement.pages}
    results = [route_page(env, fixed[env.page]) for env in (_laid_on(e, problem, laid, runs[e.page]) for e in envs)]
    return Routes(
        tuple(r[0] for r in results),
        tuple(n for r in results for n in r[1]),
        tuple(f for r in results for f in r[2]),
    )
