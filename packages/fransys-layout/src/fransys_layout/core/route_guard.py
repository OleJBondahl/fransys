"""Stage 6 guard (R391, R419): a fixed wire meeting another net is rerouted by A*, else warned; a met trunk is rerouted as one tree (KI-731)."""

from __future__ import annotations

from dataclasses import replace
from itertools import pairwise
from typing import TYPE_CHECKING, Literal, NamedTuple

from .clearance import WALLS, KeepKind, Own, room
from .errors import CoreError
from .flow_values import CrossLink
from .net_keys import net_of_key
from .outputs import Refused, Wire
from .route_astar import Leg, astar, simplify, tidy
from .route_env import hard_keeps, is_tapped, own_syms, pin_exit, pin_point
from .route_tree import _joined, on_segment, stop_at_own, tree
from .values import Box, Finding, PinRef

if TYPE_CHECKING:
    from collections.abc import Sequence

    from .clearance import Keep
    from .occupancy import Occupancy
    from .route_env import Drawn, Rise, RouteEnv
    from .values import XY


def _in_hard(env: RouteEnv, wire: Wire, net: str, keeps: Sequence[Keep], edge: Literal["open", "closed"] = "open") -> tuple[Keep, ...]:
    """The hard keeps a run of the wire shares interior with; its own symbols are excepted, an anchor never is (its text, R2608)."""
    own = own_syms(env, net, wire.net)
    return tuple(
        k
        for (ax, ay), (bx, by) in pairwise(wire.points)
        for k in room(Box(min(ax, bx), min(ay, by), abs(bx - ax), abs(by - ay)), keeps, edge=edge, own=Own(own, {KeepKind.ANCHOR}))
    )


def _over_tip(env: RouteEnv, wire: Wire) -> bool:
    """Whether a wire passes a pin or a power symbol's port it does not end on and gets no dot at: el's WIRE_OVER_TERMINAL_TIP.

    `page_junctions` dots a passed pin of the wire's own key, so a trunk or a stacked drop passes those as before.
    """
    own, ends = set(env.net_pins.get(wire.net, ())), (wire.points[0], wire.points[-1])
    tips = [(q.x, q.y) for sym, p in env.placed.items() for q in p.pin_xy if (q.x, q.y) not in ends and PinRef(sym, q.pin) not in own]
    net = net_of_key(wire.net)
    tips += [k.port for k in env.obstacles if k.kind == KeepKind.ANCHOR and k.port is not None and k.port not in ends and k.net != net]
    return any(on_segment(t, a, b) for a, b in pairwise(wire.points) for t in tips)


def _snap(end: XY, toward: XY, step: int) -> XY:
    """The wiring-grid point nearest `end` on its straight run toward `toward`."""
    (x, y), (tx, ty) = end, toward
    if x == tx and y != ty:
        return x, y + (-y % step if ty > y else -(y % step))
    return x + (-x % step if tx > x else -(x % step)), y


def _inside(box: Box, end: XY) -> bool:
    """Whether `end` is in the interior of `box`."""
    return box.x < end[0] < box.x + box.w and box.y < end[1] < box.y + box.h


def _reach(env: RouteEnv, end: XY, toward: XY) -> tuple[XY, ...] | None:
    """From a wire's end to a wiring-grid point: along its own run, else out of its footprint."""
    step = env.options.wiring_grid
    hit = next(((p, q.pin) for p in env.placed.values() for q in p.pin_xy if (q.x, q.y) == end), None)
    snapped = _snap(end, toward, step)
    if not (snapped[0] % step or snapped[1] % step) and not (hit and is_tapped(env, hit[0].sym, end)):
        return (end, snapped)
    if hit is None:
        body = next((p for p in env.placed.values() if _inside(p.body, end)), None)
        if body is not None:
            msg = f"a wire end at {end} is inside the body of {body.sym} at none of its pins; end it at a pin or outside its body"
            raise CoreError(msg)
        return None
    out = pin_exit(env, hit[0].sym, hit[1], end)
    blocked = {(x // step, y // step) for pts in env.blocked_ends.values() for x, y in pts}
    return None if (out[-1][0] // step, out[-1][1] // step) in blocked else out  # R482, R472


def _again(env: RouteEnv, grid: Occupancy, wire: Wire, net: str) -> tuple[XY, ...] | None:
    """The ends joined by A*; an off-grid end leaves along its run or out of its footprint."""
    step = env.options.wiring_grid
    head = _reach(env, wire.points[0], wire.points[1])
    tail = _reach(env, wire.points[-1], wire.points[-2])
    if head is None or tail is None:
        return None
    start, goal = ((x // step, y // step) for x, y in (head[-1], tail[-1]))
    leg = Leg(net, start, goal, frozenset((start, goal)), own=own_syms(env, net, wire.net))
    path = astar(grid, leg, env.options)
    if path is None:
        return None
    joined = grid.own(goal, net)  # an end that joins its net's other wire stops at the first cell of that wire
    path = stop_at_own(grid, net, path) if joined else path
    (gx, gy), (qx, qy) = goal, path[-1]
    past = (gx + (gx > qx) - (gx < qx), gy + (gy > qy) - (gy < qy))
    if wire.kind in ("drop", "riser") and path[-1] != goal and not grid.own(past, net):
        return None  # the trunk ended at the old foot, so a moved one would leave it a stub (R7549)
    back = [] if joined else [tail[i] for i in range(len(tail) - 2, -1, -1)]  # the tail chain read from the grid point to the pin
    return tidy((*head[:-1], *simplify(path, step), *back))


def _warn(env: RouteEnv, wire: Wire, net: str) -> Finding:
    text = (
        f"net {net} has a {wire.kind} wire from {wire.points[0]} to "
        f"{wire.points[-1]} that meets another net and has no free path, so it stays as "
        "placed: move a symbol or widen the gap beside it"
    )
    return Finding("WIRE_MEETS_NODE", text, env.page, net)


def _meets(
    env: RouteEnv,
    grid: Occupancy,
    wire: Wire,
    net: str,
    hard: tuple[Keep, ...],
) -> bool:
    """Whether a wire meets a foreign net or a hard keep, a lane of the same fan included (KI-919).

    A hanging or marker keep does not count against a fixed wire here: `_on_marker` sends it round a reference (layout-0690).
    """
    hits = _in_hard(env, wire, net, hard)
    if wire.kind != "routed":
        hits = tuple(k for k in hits if k.kind in WALLS)
    return bool(grid.conflicts(net, wire.points)) or bool(hits) or _over_tip(env, wire)


def _on_marker(env: RouteEnv, wire: Wire, net: str, hard: tuple[Keep, ...]) -> bool:
    """Whether a wire meets another net's reference box, its edge included, one on the wire's own symbol too."""
    marks = [k for k in hard if k.kind == KeepKind.MARKER]
    marks = [k._replace(owner="") if k.net is not None and net_of_key(k.net) != net else k for k in marks]
    return bool(_in_hard(env, wire, net, marks, "closed"))


def _settle(
    env: RouteEnv,
    grid: Occupancy,
    wire: Wire,
    hard: tuple[Keep, ...],
) -> tuple[Wire, bool]:
    """A marked two-end wire that meets is unmarked and rerouted, marked anew; True if it has no way."""
    net = net_of_key(wire.net)
    if not _meets(env, grid, wire, net, hard) and not _on_marker(env, wire, net, hard):
        return wire, False
    grid.unmark_wire(net, wire.points)
    points = _again(env, grid, wire, net)
    if points is not None and (_meets(env, grid, w := replace(wire, points=points, kind="routed"), net, hard) or _on_marker(env, w, net, hard)):
        points = None
    routed = wire if points is None else replace(wire, points=points, kind="routed")
    grid.mark_wire(net, routed.points)
    return routed, points is None


def _on_line(trunk: Wire, p: XY) -> bool:
    (x0, y), (x1, _) = trunk.points[0], trunk.points[-1]
    return p[1] == y and min(x0, x1) <= p[0] <= max(x0, x1)


class _Tree(NamedTuple):
    """What a trunk becomes: its wires, the reference it hands the loop, and the taps and rises it took over."""

    wires: tuple[Wire, ...]
    lost: tuple[Refused, ...] = ()
    taps: tuple[int, ...] = ()
    rises: tuple[Rise, ...] = ()


def _pin_at(env: RouteEnv, p: XY, key: str) -> PinRef | None:
    """The pin of the net `key` standing at `p`; a foreign pin there is no end of this net (KI-947)."""
    return next((r for r in env.net_pins.get(net_of_key(key), ()) if pin_point(env, r.sym, r.pin) == p), None)


def _taps(drawn: Drawn, trunk: Wire) -> tuple[tuple[int, ...], tuple[Rise, ...]]:
    """The drops and risers that end on the trunk's line, by index, and the rises aimed at it."""
    taps = tuple(j for j, w in enumerate(drawn.wires) if w.net == trunk.net and w.kind in ("drop", "riser") and _on_line(trunk, w.points[-1]))
    return taps, tuple(r for r in drawn.rises if r.net == trunk.net and _on_line(trunk, r.target))


def _retree(env: RouteEnv, grid: Occupancy, drawn: Drawn, i: int) -> tuple[tuple[Wire, ...], dict[int, Wire]] | None:
    """A trunk rerouted as one tree over the points of all its taps, and the drops it cuts; None, trunk marked as placed, when there is none.

    The tree ends where it meets a drop, never along it (`route_tree.tree`); a drop whose foot no pin, tree wire or other
    drop holds is cut back to the tree, the grid re-marked, so no foot dangles. The first-to-last reroute dropped every inner tap (KI-731).
    """
    trunk, net = drawn.wires[i], net_of_key(drawn.wires[i].net)
    taps, aimed = _taps(drawn, trunk)
    first, last = trunk.points[0], trunk.points[-1]
    inner = dict.fromkeys(p for p in (*(drawn.wires[j].points[-1] for j in taps), *(r.target for r in aimed)) if p not in (first, last))
    grid.unmark_wire(net, trunk.points)
    reached = [_reach(env, first, last), _reach(env, last, first), *(_reach(env, p, last) for p in inner)]
    anchors = [a for a in reached if a is not None]
    drops = {j: drawn.wires[j] for j in taps if drawn.wires[j].points[-1] not in {r.target for r in aimed}}
    found = tree(env, grid, CrossLink(net, ()), anchors, tuple(drops.values())) if len(anchors) == len(reached) else None
    if found is None:
        grid.mark_wire(net, trunk.points)
        return None
    shorter = {
        j: replace(d, points=_joined(d.points, [w.points for w in found]))
        for j, d in drops.items()
        if _pin_at(env, d.points[-1], trunk.net) is None
        and not any(on_segment(d.points[-1], a, b) for w in (*found, *(e for k, e in drops.items() if k != j)) for a, b in pairwise(w.points))
    }
    for j, d in shorter.items():
        grid.unmark_wire(net, drops[j].points)
        grid.mark_wire(net, d.points)
    return tuple(replace(w, net=trunk.net) for w in found), shorter


def _pins(env: RouteEnv, drawn: Drawn, wire: Wire) -> tuple[tuple[PinRef, ...], tuple[int, ...], tuple[Rise, ...]]:
    """The pins at the ends and taps of the trunk `wire`, with its taps and rises: pins only; what a loss joins is `cut_loss.withdrawn`."""
    taps, aimed = _taps(drawn, wire)
    at = (wire.points[0], wire.points[-1], *(drawn.wires[j].points[0] for j in taps))
    pins = tuple(q for q in (*(_pin_at(env, p, wire.net) for p in at), *(r.pin for r in aimed)) if q is not None)
    return pins, taps, aimed


def _hand(env: RouteEnv, drawn: Drawn, i: int) -> _Tree | None:
    """A wire still meeting with no way keeps no wire: the pins of its ends and taps are one Refused for the reference loop.

    None when it has no pin: the wire is then warned, never kept silently.
    """
    wire = drawn.wires[i]
    pins, taps, aimed = _pins(env, drawn, wire if wire.kind not in ("drop", "riser") else _no_length(wire.net, wire.points[-1]))
    return _Tree((), (Refused(net_of_key(wire.net), pins),), taps, aimed) if pins else None


def _no_length(net: str, at: XY) -> Wire:
    """The trunk of a lane that has no trunk wire: no length, at the point its taps end."""
    return Wire(net, 0, (at, at), "trunk")


def hand_rise(env: RouteEnv, drawn: Drawn, rise: Rise) -> Refused:
    """A rise no path was found for hands the trunk it aims at (layout-0610); a lane with no trunk wire is a trunk of no length at its target."""
    trunk = next((w for w in drawn.wires if w.kind == "trunk" and w.net == rise.net and _on_line(w, rise.target)), None)
    pins = _pins(env, drawn, trunk or _no_length(rise.net, rise.target))[0]
    return Refused(rise.net, pins)


def _settled(env: RouteEnv, grid: Occupancy, drawn: Drawn, hard: tuple[Keep, ...], first: str) -> tuple[dict[int, tuple[Wire, ...]], list[int]]:
    """Every wire marked, then those of kind `first` and the rest: what each becomes, and the ones with no way."""
    wires, stuck = list(drawn.wires), list[int]()
    kept: dict[int, tuple[Wire, ...]] = {}
    for w in wires:
        grid.mark_wire(net_of_key(w.net), w.points)
    for i in [*(i for i, w in enumerate(wires) if w.kind == first), *(i for i, w in enumerate(wires) if w.kind != first)]:
        if wires[i].kind == "trunk" and not _meets(env, grid, wires[i], net_of_key(wires[i].net), hard):
            kept[i] = (wires[i],)
        elif wires[i].kind == "trunk":
            found = _retree(env, grid, drawn, i)
            kept[i], shorter = found or ((wires[i],), {})
            for j, drop in shorter.items():
                wires[j] = drop
            stuck += [i] * (found is None)
        else:
            w, no_way = _settle(env, grid, wires[i], hard)
            kept[i] = (w,)
            stuck += [i] * no_way
    return kept, stuck


def guard(env: RouteEnv, grid: Occupancy, drawn: Drawn, first: str = "trunk") -> Drawn:
    """Every fixed wire is marked first (R535 R-D); the wires of kind `first`, trunks by default (R439), then the rest: a meeting one is rerouted.

    A trunk is rerouted as one tree over its taps (KI-731). A wire with no way is kept while the others settle; one that
    still meets then is warned, or its pins go to the reference loop.
    """
    hard, wires = hard_keeps(env), drawn.wires
    kept, stuck = _settled(env, grid, drawn, hard, first)
    walls = tuple(k for k in hard if k.kind in WALLS)
    doomed = {i: wires[i] for i in stuck if wires[i].kind != "trunk" and _in_hard(env, wires[i], net_of_key(wires[i].net), walls)}
    for w in doomed.values():
        grid.unmark_wire(net_of_key(w.net), w.points)  # it can never stand, so it blocks no other while they are tested (R6524)
    still = [i for i in stuck if i in doomed or _meets(env, grid, wires[i], net_of_key(wires[i].net), hard)]
    for w in doomed.values():
        grid.mark_wire(net_of_key(w.net), w.points)
    trunk_of = {j: i for i, w in enumerate(wires) if w.kind == "trunk" for j in _taps(drawn, w)[0]}
    handed = {i: t for i in dict.fromkeys(trunk_of.get(s, s) for s in still) if (t := _hand(env, drawn, i))}
    gone = {j for t in handed.values() for j in t.taps}
    for i in (*handed, *gone):
        for w in kept[i]:
            grid.unmark_wire(net_of_key(w.net), w.points)
    warned = tuple(
        _warn(env, wires[i], net_of_key(wires[i].net))
        for i in still
        if trunk_of.get(i, i) not in handed and _meets(env, grid, kept[i][0], net_of_key(wires[i].net), hard)
    )
    return replace(
        drawn,
        wires=tuple(w for i in range(len(wires)) if i not in gone for w in (handed[i].wires if i in handed else kept[i])),
        findings=drawn.findings + warned,
        rises=tuple(r for r in drawn.rises if not any(r in t.rises for t in handed.values())),
        lost=drawn.lost + tuple(r for t in handed.values() for r in t.lost),
    )
