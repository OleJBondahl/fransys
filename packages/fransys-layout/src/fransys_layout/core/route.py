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

from fransys_model.kernel import UnionFind

from .band import lane_offset
from .clearance import KeepKind
from .cut_pieces import joined, key
from .flow_values import CrossLink
from .geometry import row_of
from .jog_rows import taken_rows
from .junctions import page_junctions
from .occupancy import Occupancy
from .outputs import PageRoutes, Refused, Routes, Wire
from .route_counts import counts, demand
from .route_env import Drawn, hard_keeps, ink_parts, lost_key, pin_point, route_envs, withheld
from .route_fixed import Fixed, Laid, fixed_page, fixed_wires
from .route_guard import guard, hand_rise
from .route_labels import page_labels, seated
from .route_leads import lead_wires
from .route_negotiate import Negotiated, negotiate
from .route_runs import alone_annexes, stand_runs
from .route_tree import mark_anchors, on_segment, tree
from .route_trunk import Line, arrow_taps
from .route_wires import join_wires, lane_wires, nest_jogs
from .score_wiring import bundles
from .values import Box, Finding

if TYPE_CHECKING:
    from collections.abc import Sequence

    from .annex_values import AnnexBox
    from .clearance import Keep
    from .flow_values import Attach, CutResult
    from .jog_rows import Taken
    from .outputs import Placements, StripRun
    from .route_env import Rise, RouteEnv
    from .values import Options, PlacementProblem


def _taken(env: RouteEnv, laid: Drawn) -> tuple[Taken, ...]:
    """The rows a jog bend must not land on: trunk lane lines, laid runs and wire ends (R428)."""
    grid = env.options.wiring_grid
    lines = [(t.y + (lane_offset(k, grid) if env.fans[t.fan].bundled else 0), t.x0, t.x1) for t in env.trunks for k in range(t.lanes)]
    runs = [s for w in laid.wires for s in pairwise(w.points)]
    ends = [(w.points[i][1], w.points[i][0], w.points[i][0]) for w in laid.wires for i in (0, -1)]
    return (*lines, *taken_rows(runs), *ends)


def _fixed_wires(env: RouteEnv, fixed: Fixed) -> Drawn:
    """Lane wires, joins and nested jogs of one page, between its leads and its trunks (stage 6a's)."""
    out = lead_wires(env)
    for col in env.columns:
        out += lane_wires(env, col) + join_wires(env, col)
    jogs = tuple(j for j in out.jogs if lost_key(j.net, j.ends) not in env.lost)
    nested = nest_jogs(env, jogs, _taken(env, out), hard_keeps(env))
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
    """Every footprint and obstacle box is hard; each owner is admitted at its pins' port cells."""
    _mark_edge_ring(grid)
    nets = {(r.sym, r.pin): n for n, refs in env.net_pins.items() for r in refs}
    for sym, p in env.placed.items():
        grid.mark_box(p.footprint, edge="closed")
        for q in p.pin_xy:
            if (sym, q.pin) in nets:
                _admit_port(grid, (q.x, q.y), sym, nets[sym, q.pin])
    for k in env.obstacles:
        grid.mark_box(k.box, edge="closed")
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


def _join(union: UnionFind[str], ends: Sequence[Attach]) -> None:
    for a in ends[1:]:
        union.union(key(ends[0].pin), key(a.pin))


def _part_wires(links: Sequence[Sequence[Attach]], trunks: Sequence[Sequence[Attach]]) -> list[list[Attach]]:
    """The ends each wire of one ink part joins: links that meet in a pin share a wire, and links a trunk joins stay apart (no loop)."""
    wired, met = UnionFind[str](), UnionFind[str]()
    for ends in trunks:
        _join(met, ends)
    for ends in links:
        _join(wired, ends)
        _join(met, ends)
    first = links[0][0]
    wires: dict[str, list[Attach]] = {}
    for ends in links:
        if met.find(key(ends[0].pin)) != met.find(key(first.pin)):
            _join(wired, (first, ends[0]))
            _join(met, (first, ends[0]))
    for a in dict.fromkeys(a for ends in links for a in ends):
        wires.setdefault(wired.find(key(a.pin)), []).append(a)
    return list(wires.values())


def _links_here(env: RouteEnv) -> list[CrossLink]:
    """Each net's link ends here that the cut's ink and a cell's through pins join, one wire per group of links no trunk joins (layout-0634).

    A tag pair joins its ends (layout-0440); a part already lost is withheld, its pins carry a reference (REFERENCE-PAIR).
    An end alone in its part, whose ink conductor reaches a pin a trunk draws, joins that pin: the trunk lacks the end.
    """
    ink = ink_parts(env)
    links = [*_row_wrapped(env), *(ln for ln in env.cross_links if not ln.tagged)]
    todo: list[CrossLink] = []
    trunked = {t.fan for t in env.trunks}
    drawn = [a for f in env.fans.values() if f.id in trunked for a in f.attached if a.pin.sym in env.placed]
    for net in dict.fromkeys(ln.net for ln in links):
        parts: dict[str, dict[int, list[Attach]]] = {}
        for k, a in ((k, a) for k, ln in enumerate(links) if ln.net == net for a in ln.ends if a.pin.sym in env.placed):
            parts.setdefault(ink.find(key(a.pin)), {}).setdefault(k, []).append(a)
        trunks = [[a for a in f.attached if a.net == net] for f in env.fans.values() if f.id in trunked]
        for part in parts.values():
            wires = _part_wires(list(part.values()), trunks)
            if len(wires) == len(wires[0]) == 1 and (x := _drawn_partner(ink, net, wires[0][0], drawn)):
                wires[0].append(x)
            todo += [CrossLink(net, tuple(p)) for p in wires if len(p) > 1 and lost_key(net, tuple(a.pin for a in p)) not in env.lost]
    return [replace(link, part=sum(o.net == link.net for o in todo[:k])) for k, link in enumerate(todo)]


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
        line = Line(fan := env.fans[tr.fan], tr, fan.id if fan.bundled else fan.nets[0], env.options.wiring_grid)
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
    labels, standing, unplaced, needs = page_labels(env, drawn.wires)
    todo = _links_here(env)
    todo = sorted(todo, key=lambda ln: _span(env, ln))
    grid = _grid(env, drawn.wires, standing)
    for link in todo:
        mark_anchors(env, grid, link)
    nego = negotiate(env, grid, todo, drawn.rises)
    lost = {lost_key(r.net, r.ends): r for r in (*drawn.lost, *_lost(env, drawn, nego))}
    wires = _shorn(env, drawn.wires + nego.risen + tuple(w for ws in nego.routed for w in ws), drawn.rises, nego.risen)
    bare = _bare_routes(env, todo)
    wanted = drawn.wires + nego.risen + tuple(w for ws in bare for w in ws)
    dots, pieces = page_junctions(env, wires)
    page = PageRoutes(env.page, wires, demand(wanted, env.gaps), counts(wires, bundles(env.fans.values())), dots, labels, needs, pieces)
    return page, tuple(lost.values()), (*drawn.findings, *unplaced)


PageResult = tuple[PageRoutes, tuple[Refused, ...], tuple[Finding, ...]]


def _laid_on(env: RouteEnv, problem: PlacementProblem, laid: Laid, runs: Sequence[StripRun]) -> RouteEnv:
    """The page env with its markers, its annexes and the labels the round before stood.

    The strip tags of its runs come last: a terminal's point takes the corner next to it, the strip tag the rung above.
    """
    tags, stood = stand_runs(problem, env.placed, runs)
    return replace(
        env,
        markers=tuple(m for m in laid.markers if m.page == env.page),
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
