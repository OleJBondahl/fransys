"""Stage 6 trees: one net's ends joined by A*, the first pair, then each end to the net's tree."""

from __future__ import annotations

from dataclasses import replace
from itertools import pairwise
from typing import TYPE_CHECKING

from fransys_model.kernel import natural_key

from .flow_values import CrossLink
from .occupancy import cells_between
from .outputs import Wire
from .route_astar import Leg, astar, simplify, tidy
from .route_env import own_syms, pin_exit, pin_point

if TYPE_CHECKING:
    from collections.abc import Collection, Sequence

    from .occupancy import Occupancy
    from .route_env import Rise, RouteEnv
    from .values import XY

MIN_ENDS = 2  # a net with fewer placed ends has nothing to join


def end_anchors(env: RouteEnv, link: CrossLink | Rise) -> list[tuple[str, tuple[XY, ...]]]:
    """Each end's anchor under the link's key, as marked on the map: its pin, then the grid point where A* starts; a rise has none.

    The first two ends keep the link's order; every further end follows in `natural_key` order.
    """
    if not isinstance(link, CrossLink):
        return []
    found = [(a, pin) for a in link.ends if (pin := pin_point(env, a.pin.sym, a.pin.pin)) is not None]
    rest = sorted(found[2:], key=lambda e: natural_key(f"{e[0].pin.sym}.{e[0].pin.pin}"))
    return [(link.key, pin_exit(env, a.pin.sym, a.pin.pin, pin)) for a, pin in [*found[:2], *rest]]


def mark_anchors(env: RouteEnv, grid: Occupancy, link: CrossLink) -> None:
    """The link's anchor runs on the map (R391): the cell before a port is kept for its net, a foreign wire may cross it, never seal it."""
    for net, run in end_anchors(env, link):
        grid.mark_wire(net, run)


def _on_text(grid: Occupancy, run: Sequence[XY]) -> bool:
    """True when the anchor run covers a standing label's cell (layout-0582)."""
    return any(c in grid.labelled for a, b in pairwise(run) for c in cells_between(a, b, grid.step))


def _cell(p: XY, step: int) -> XY:
    return (p[0] // step, p[1] // step)


def on_segment(p: XY, a: XY, b: XY) -> bool:
    """Whether `p` is on the straight segment `a`-`b`."""
    return min(a[0], b[0]) <= p[0] <= max(a[0], b[0]) and min(a[1], b[1]) <= p[1] <= max(a[1], b[1])


def _held(path: Sequence[XY], wire: Sequence[XY], step: int) -> set[XY]:
    """The path's cells that the tidied wire still passes; tidy drops a backtrack corner at an end."""
    segs = list(pairwise(wire))
    return {c for c in path if any(on_segment((c[0] * step, c[1] * step), a, b) for a, b in segs)}


def _meets(a: XY, tree_seg: tuple[XY, XY], i: int, sign: int, reach: int) -> list[int]:
    """The distances from `a` along axis `i` (direction `sign`, to `reach`) where the tree segment touches the run; an overlap gives its near end."""
    p, q = tree_seg
    tp, tq = (p[i] - a[i]) * sign, (q[i] - a[i]) * sign
    if p[1 - i] == q[1 - i] == a[1 - i]:
        near, far = max(0, min(tp, tq)), min(reach, max(tp, tq))
        return [] if near > far or max(tp, tq) <= 0 < reach else [near]
    across = tp == tq and 0 <= tp <= reach and min(p[1 - i], q[1 - i]) <= a[1 - i] <= max(p[1 - i], q[1 - i])
    return [tp] if across and not (tp == 0 < reach and a in (p, q)) else []  # R6197: a drop's own foot is no meet


def _meet(wire: Sequence[XY], tree: Sequence[Sequence[XY]], *, at_end: bool = True) -> list[XY]:
    """The wire with its end segment (first if not `at_end`) cut where it meets the net's tree, so it ends on the tree, never along it (KI-1530).

    A* ends at the cell the tree holds, whose origin may lie past the drawn tree point the wire meets first.
    """
    a, b = (wire[-2], wire[-1]) if at_end else (wire[1], wire[0])
    i = 0 if a[1] == b[1] else 1
    sign, reach = (1 if b[i] >= a[i] else -1), abs(b[i] - a[i])
    hits = [h for t in tree for seg in pairwise(t) for h in _meets(a, seg, i, sign, reach)]
    cut = a[i] + sign * min(hits, default=reach)
    met = (cut, b[1]) if i == 0 else (b[0], cut)
    return [*wire[:-1], met] if at_end else [met, *wire[1:]]


def _joined(wire: Sequence[XY], tree: Sequence[Sequence[XY]], *, at_end: bool = True) -> tuple[XY, ...]:
    """The wire met onto the tree (`_meet`) at its last end, or its first if not `at_end`; a wire under two ends stays."""
    return tuple(wire) if len(wire) < MIN_ENDS else tuple(tidy(_meet(wire, tree, at_end=at_end)))


def _tied(runs: Sequence[tuple[XY, XY]], seeds: Sequence[XY]) -> list[tuple[XY, XY]]:
    """The `runs` that wires join to the points `seeds`: runs join where an end of one stands on the other, never at a crossing."""
    held = [(p, p) for p in seeds]
    for a, b in held:  # grows as read
        held += [s for s in runs if s not in held and (any(on_segment(p, *s) for p in (a, b)) or any(on_segment(p, a, b) for p in s))]
    return held[len(seeds) :]


def _open(grid: Occupancy, runs: Sequence[tuple[XY, XY]]) -> set[XY]:
    """The cells of the `runs` a leg may end at."""
    return {c for a, b in runs for c in _held(cells_between(a, b, grid.step), (a, b), grid.step) if c not in grid.hard}


def _path(env: RouteEnv, grid: Occupancy, leg: Leg, *, stop: bool = False, own: Collection[XY] = ()) -> tuple[Sequence[XY], tuple[XY, ...]] | None:
    """The A* path of `leg`, to the first cell of its own net if `stop`, and its simplified wire, marked on the grid; None when A* finds none."""
    path = astar(grid, leg, env.options)
    if path is None:
        return None
    path = stop_at_own(grid, leg.net, path) if stop else path  # read before the path is marked: its own cells are not the net's
    path = path[max((i for i, cell in enumerate(path) if cell in own), default=0) :]  # the leg leaves from its last cell on `own`
    pts = simplify(path, env.options.wiring_grid)
    grid.mark_wire(leg.net, pts)
    return path, pts


def _further(
    env: RouteEnv,
    grid: Occupancy,
    link: CrossLink,
    ctx: tuple[Sequence[tuple[XY, ...]], set[XY], Sequence[Sequence[XY]], Sequence[Sequence[XY]], Sequence[tuple[XY, XY]]],
) -> tuple[Wire, ...] | None:
    """Each of `ends` by A* to the cells the tree holds, from its own fixed piece where it stands on one; None on a dead end."""
    ends, held, base, drops, fixed = ctx
    out: list[Wire] = []
    for end in ends:
        piece = _tied(fixed, end[:1])
        if piece and piece[0] in base:
            continue  # the fixed piece it stands on is in the tree already
        start, own = _cell(end[-1], grid.step), _open(grid, piece)
        leg = Leg(link.key, start, min(held), frozenset((start,)), frozenset(held), own_syms(env, link.net, link.net))
        if (got := _path(env, grid, leg, own=own)) is None:
            return None
        path, pts = got
        wire = _joined(
            tidy([*(() if path[0] in own else end), *pts]),
            [*base, *(d for d in drops if any(on_segment(pts[-1], a, b) for a, b in pairwise(d))), *(w.points for w in out)],  # R6715, as in `tree`
        )
        base = [*base, *piece]
        held.update(own, _held(path, wire, grid.step))
        if len(wire) >= MIN_ENDS:  # else the end stands on the tree: the junction joins it
            out.append(Wire(link.net, env.page, wire, "routed"))
    return tuple(out)


def tree(
    env: RouteEnv,
    grid: Occupancy,
    link: CrossLink,
    anchors: Sequence[tuple[XY, ...]] | None = None,
    drops: Sequence[Wire] = (),
) -> tuple[Wire, ...] | None:
    """The net's ends as wires: the first to the second, each further end to the cells held.

    The ends are the anchors of the link's pins, or the `anchors` given (the guard's trunk taps).
    The held cells are free for the own net; a wire ends on a `drops` wire it stands on (R5136). None on a dead end.
    """
    anchors = [run for _, run in end_anchors(env, link)] if anchors is None else anchors
    if len(anchors) < MIN_ENDS:
        return ()
    if any(_on_text(grid, run) for run in anchors):
        return None
    # the tree grows from the fixed wires an end stands on: a leg could join them twice; one run under one end is its pin's own stand
    fixed = [s for net, points in grid.laid if net == link.key for s in pairwise(points)]
    if bus := next(
        (b for b in (_tied(fixed, a[:1]) for a in anchors) if (len(b) > 1 or sum(bool(_tied(b, e[:1])) for e in anchors) > 1) and _open(grid, b)),
        None,
    ):
        return _further(env, grid, link, (anchors, _open(grid, bus), bus, (), fixed))
    start, goal = _cell(anchors[0][-1], grid.step), _cell(anchors[1][-1], grid.step)
    leg = Leg(link.key, start, goal, frozenset((start, goal)), own=own_syms(env, link.net, link.net))
    if (got := _path(env, grid, leg)) is None:
        return None
    path, pts = got
    ends = tidy([*anchors[0][:-1], *pts, *reversed(anchors[1][:-1])])
    held = [d.points for d in drops]
    for at_end, end in ((False, ends[0]), (True, ends[-1])):  # R5136: an end meets only a drop it stands on; another reaches no anchor yet
        ends = _joined(ends, [d for d in held if any(on_segment(end, a, b) for a, b in pairwise(d))], at_end=at_end)
    more = _further(env, grid, link, (anchors[2:], _held(path, ends, grid.step), [ends], held, ()))
    first = (Wire(link.net, env.page, ends, "routed"),) if len(ends) >= MIN_ENDS else ()
    return None if more is None else (*first, *more)


def _runs(grid: Occupancy, net: str) -> list[tuple[XY, XY]]:
    """The straight runs of the net's wires on the map."""
    return [((lo, k), (hi, k)) if h else ((k, lo), (k, hi)) for (h, k), row in grid.runs.items() for lo, hi, n in row if n == net]


def stop_at_own(grid: Occupancy, net: str, path: Sequence[XY]) -> Sequence[XY]:
    """The path to its first cell on its net's wire that joins the path's end: past it the path is a second run.

    A net's wires may stand in pieces: one the path only passes through does not end it.
    """
    runs = _runs(grid, net)
    tied = _tied(runs, [p for a, b in runs if path[-1] in cells_between(a, b, grid.step) for p in (a, b)])
    tree = _open(grid, tied)
    return path[: next((i for i, cell in enumerate(path) if cell in tree), len(path) - 1) + 1]


def rise_wire(env: RouteEnv, grid: Occupancy, r: Rise) -> Wire | None:
    """A rise to its trunk cell, the grid point nearest its target, then along the line to it; None when A* finds no path."""
    step = env.options.wiring_grid
    pin = pin_exit(env, r.pin.sym, r.pin.pin, r.start)
    if _on_text(grid, pin):
        return None
    start, goal = _cell(pin[-1], step), _cell((r.target[0] + step // 2, r.target[1] + step // 2), step)
    leg = Leg(r.net, start, goal, frozenset((start, goal)), own=own_syms(env, r.net, r.net))
    if (got := _path(env, grid, leg, stop=True)) is None:  # R6522: the goal is sealed; any open cell of the net's wire joined here will do
        cells = _open(grid, _tied(_runs(grid, r.net), (r.target, r.start)))
        if (got := _path(env, grid, replace(leg, targets=cells))) is None:  # no stop: another piece's wire ends no rise
            return None
    return Wire(r.net, env.page, tidy([*pin, *got[1], *([r.target] if got[0][-1] == goal else [])]), r.drawn_as)
