"""Stage 5, room: the y step each pair of consecutive cells needs for the jogs between them.

From the x solution alone (no route call): the jogs of one step form a stair whose spans take
levels from `intervals.levels`, in the order stage 6 nests them (E6); the step is
`max(wire_min, grid * (levels + 1))`. A step with no jog keeps `wire_min`.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from itertools import pairwise
from typing import TYPE_CHECKING, NamedTuple

from .flow_values import hop_wires, lane_pair
from .geometry import cell_anchor, cell_footprint, pin_xy, stair_room
from .intervals import levels
from .node_names import col_node, pin_node
from .order import net_ranks
from .pack import cell_node

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping
    from collections.abc import Set as AbstractSet

    from .flow_values import Cell
    from .pack import PlacedColumn
    from .place_env import PageEnv
    from .values import PinRef

Step = tuple[str, int, int]  # (column id, lane, index of the upper cell)


class _Jog(NamedTuple):
    step: Step
    row: int
    top_x: int
    bottom_x: int
    net: str


def origins(env: PageEnv, x: Mapping[str, int]) -> dict[str, int]:
    """The x origin of each symbol: where its first lane puts it, as stage 5 assembles it."""
    out: dict[str, int] = {}
    for pc in env.pcs.values():
        for lane, cells in enumerate(pc.lanes):
            for cell in cells:
                if cell.sym not in out:
                    ax, _ = cell_anchor(env.syms[cell.sym], cell)
                    out[cell.sym] = x[col_node(pc.id)] + pc.offsets[lane] - ax
    return out


def _wires(
    env: PageEnv, pc: PlacedColumn, net_of: Mapping[PinRef, str], pins: Mapping[str, tuple[PinRef, ...]]
) -> Iterator[tuple[Step, Cell, str, Cell, str, str]]:
    """The wires between consecutive cells of a column: each lane's own, and the chain hops (route draws the same, `hop_wires`)."""
    for li, cells in enumerate(pc.lanes):
        for i, (a, b) in enumerate(pairwise(cells)):
            if not isinstance(ends := lane_pair(a, b, net_of), str):
                yield (pc.id, li, i), a, ends[0].pin, b, ends[1].pin, net_of[ends[0]]
    for i, _, _, net, pa, pb in hop_wires(env.columns[pc.id], net_of, pins):
        if pa and pb:
            yield (pc.id, 0, i), pc.lanes[0][i], pa.pin, pc.lanes[0][i + 1], pb.pin, net


def _head_rooms(env: PageEnv) -> dict[Step, int]:
    """Room for the head hop of a member lane below a box: one row per wire of the hop and the jog lanes, a cross-link between two rows."""
    pins, rooms = {n.id: {r.sym for r in n.pins} for n in env.problem.nets}, Counter[Step]()
    for pc in env.pcs.values():
        where = {c.sym: (li, i) for li, cells in enumerate(pc.lanes) for i, c in enumerate(cells)}
        for li, end in enumerate(env.columns[pc.id].heads):
            lane, k = where[end.pin.sym] if end.pin is not None and not end.pin.pin else (0, 0)
            rooms[pc.id, lane, k - 1] += k and sum({pc.lanes[li][0].sym, pc.lanes[lane][k - 1].sym} <= syms for syms in pins.values())
    return {s: env.options.wiring_grid * (n + env.options.jog_lanes) for s, n in rooms.items() if n}


def _no_row(env: PageEnv, y: Mapping[str, int], pc: PlacedColumn, end: tuple[int, int, str], target: tuple[tuple[int, int], Cell, str]) -> bool:
    """True when the join's two pins stand level or one grid apart in y, so its stair has room 0."""
    (li, i, pin_a), ((tl, ti), bottom, pin) = end, target
    cell = pc.lanes[li][i]
    yt = y[cell_node(pc.id, li, i)] + pin_xy(env.syms[cell.sym], cell, pin_a)[1]
    yb = y[cell_node(pc.id, tl, ti)] + pin_xy(env.syms[bottom.sym], bottom, pin)[1]
    return stair_room(0, abs(yt - yb), env.options.wiring_grid) < 1


def _net_wires(env: PageEnv, step: Step, foot: Cell, target: Cell) -> Iterator[tuple[Step, Cell, str, Cell, str, str]]:
    """Each net's wire between a foot and its target, one per pin pair."""
    for net in env.problem.nets:
        for ra in (r for r in net.pins if r.sym == foot.sym):
            for rb in (r for r in net.pins if r.sym == target.sym):
                yield step, foot, ra.pin, target, rb.pin, net.id


def _join_wires(
    env: PageEnv, pc: PlacedColumn, y: Mapping[str, int] | None, busy: AbstractSet[Step]
) -> Iterator[tuple[Step, Cell, str, Cell, str, str]]:
    """The nets of a lane end's join into another lane, where `y` leaves it no row or its step holds jogs (R456).

    With no `y` (the page not yet solved) no join is reserved; every other join keeps its bend.
    """
    if y is None:
        return
    col = env.columns[pc.id]
    where = {c.sym: (li, i) for li, cells in enumerate(pc.lanes) for i, c in enumerate(cells)}
    near, far = (col.heads, col.feet) if pc.flipped else (col.feet, col.heads)
    for li, end, at in [(li, e, -1) for li, e in enumerate(near)] + [(li, e, 0) for li, e in enumerate(far)]:
        cell = pc.lanes[li][at]
        pin_a = cell.top_pin if at == 0 else cell.bottom_pin
        pin = end.pin
        into = where.get(pin.sym) if pin and pin.pin and end.is_join and pin_a else None
        if into is None or pin is None or pin_a is None:
            continue
        target = pc.lanes[into[0]][into[1]]
        step = (pc.id, into[0], into[1] - (pin.pin != target.bottom_pin))  # a join on the target's south pin bends below it
        if step[2] >= -1 and (step in busy or _no_row(env, y, pc, (li, at % len(pc.lanes[li]), pin_a), (into, target, pin.pin))):
            yield from (w for w in _net_wires(env, step, cell, target) if w[5] == end.net)


def _moved(env: PageEnv, origin: Mapping[str, int], pc: PlacedColumn, wires: Iterator[tuple[Step, Cell, str, Cell, str, str]]) -> Iterator[_Jog]:
    """The wires whose two pins differ in x."""
    for step, a, pin_a, b, pin_b, net in wires:
        xa = origin[a.sym] + pin_xy(env.syms[a.sym], a, pin_a)[0]
        xb = origin[b.sym] + pin_xy(env.syms[b.sym], b, pin_b)[0]
        if xa != xb:
            yield _Jog(step, pc.row, xa, xb, net)


def _box_jogs(env: PageEnv, x: Mapping[str, int], origin: Mapping[str, int]) -> Iterator[_Jog]:
    """The wires from a column's end cell to a box pin that differ in x: the head's bends at step -1, the foot's below the last cell."""
    for pc in env.pcs.values():
        for e in env.columns[pc.id].box_pins:
            i = len(pc.lanes[e.lane]) - 1 if e.foot else 0
            cell, to = pc.lanes[e.lane][i], x.get(pin_node(e.pin.sym, e.pin.pin))
            pin = cell.bottom_pin if e.foot else cell.top_pin
            if not e.trunk and pin and to is not None and (at := origin[cell.sym] + pin_xy(env.syms[cell.sym], cell, pin)[0]) != to:
                yield _Jog((pc.id, e.lane, i if e.foot else -1), pc.row, at, to, e.net)


def _jogs(env: PageEnv, x: Mapping[str, int], y: Mapping[str, int] | None) -> list[_Jog]:
    """Every wire between consecutive cells of a lane, or of a chain hop, whose two pins differ in x, then the foot joins `_join_wires` keeps."""
    nets, origin, pins = {r: n.id for n in env.problem.nets for r in n.pins}, origins(env, x), {n.id: n.pins for n in env.problem.nets}
    out = [j for pc in env.pcs.values() for j in _moved(env, origin, pc, _wires(env, pc, nets, pins))]
    out += _box_jogs(env, x, origin)
    busy = {j.step for j in out}
    return out + [j for pc in env.pcs.values() for j in _moved(env, origin, pc, _join_wires(env, pc, y, busy))]


def _routed_rooms(env: PageEnv) -> dict[Step, int]:
    """Room for a cross-link inside a lane: beside a cell that lacks the facing pin (layout-0482), and at a pin where a link meets the lane wire."""
    pairs = [((pc.id, li, i), a, b) for pc in env.pcs.values() for li, cells in enumerate(pc.lanes) for i, (a, b) in enumerate(pairwise(cells))]
    lacking = {(b if a.bottom_pin else a).sym for _, a, b in pairs if frozenset((a.sym, b.sym)) in env.flow.joined}
    ended = {(e.pin.sym, e.pin.pin) for ln in env.flow.cross_links if not ln.tagged for e in ln.ends}
    need = env.options.wire_min + 2 * env.options.wiring_grid
    tapped = [{a.pin.sym for a in ln.ends} for ln in env.flow.cross_links if ln.ends[2:] and not ln.tagged]  # a further end leaves between the two
    return {
        k: need
        for k, a, b in pairs
        if lacking & {a.sym, b.sym} or ended & {(a.sym, a.bottom_pin), (b.sym, b.top_pin)} or any({a.sym, b.sym} <= syms for syms in tapped)
    }


def _beside(env: PageEnv, origin: Mapping[str, int], j: _Jog) -> Iterator[tuple[Step, int]]:
    """Each step of a lane beside jog `j` (its upper cell, another lower one) whose lower cell spans the jog's top x, with its rise above its pin.

    The jog is drawn across that cell's top edge; with no room there a wide cell leaves the net no row to run in.
    """
    pc, lane, i = env.pcs[j.step[0]], j.step[1], j.step[2]
    if i < 0:
        return
    own = pc.lanes[lane]
    for li, cells in enumerate(pc.lanes):
        if li == lane or len(cells) <= i + 1 or cells[i].sym != own[i].sym:
            continue
        below = cells[i + 1]
        if len(own) > i + 1 and below.sym == own[i + 1].sym:
            continue
        fp = cell_footprint(env.syms[below.sym], below)
        if origin[below.sym] + fp.x <= j.top_x <= origin[below.sym] + fp.x + fp.w:
            yield (pc.id, li, i), pin_xy(env.syms[below.sym], below, below.top_pin)[1] - fp.y if below.top_pin else 0


def step_rooms(env: PageEnv, x: Mapping[str, int], y: Mapping[str, int] | None = None) -> dict[Step, int]:
    """The pin-to-pin y step of each cell pair that has a jog; the others keep wire_min. `y` is the page solved before the join rooms."""
    groups: dict[tuple[int, int, bool], list[_Jog]] = defaultdict(list)
    for j in _jogs(env, x, y):
        groups[j.row, j.step[2], j.bottom_x < j.top_x].append(j)
    grid, origin, nets = env.options.wiring_grid, origins(env, x), net_ranks(env.problem)
    rooms: dict[Step, int] = _routed_rooms(env) | _head_rooms(env)
    for (_, _, left), group in groups.items():
        ordered = sorted(group, key=lambda j: (j.top_x, j.bottom_x, nets[j.net]), reverse=not left)
        spans = [(min(j.top_x, j.bottom_x), max(j.top_x, j.bottom_x)) for j in ordered]
        for j, level in zip(ordered, levels(spans, range(len(ordered))), strict=True):
            need = grid * (level + env.options.jog_lanes)
            rooms[j.step] = max(rooms.get(j.step, 0), need, env.options.wire_min)
            for step, rise in _beside(env, origin, j):
                rooms[step] = max(rooms.get(step, 0), rooms[j.step] + rise)
    return rooms
