"""Stage 5, y: one constraint graph per page; stacks, trunks between, row groups level."""

from __future__ import annotations

from dataclasses import replace
from itertools import combinations
from typing import TYPE_CHECKING

from fransys_model.kernel import natural_key

from .arrow_reserve import annex_room, end_widths
from .clearance import Keep, KeepKind, reach
from .constraints import Graph
from .cut_end_rooms import arrow_room, stub_room
from .errors import CoreError
from .geometry import cell_anchor, cell_footprint, overlaps, pin_xy, union, view_of
from .geometry import shift as moved
from .marker_flags import pair_steps
from .node_names import box_y_node
from .pack import box_edge, cell_node
from .place_accept import accept
from .place_align import page_aligns
from .place_foreign import clear_foreign
from .place_levels import Span, _below, _reachable, trunk_levels
from .place_ring import ring
from .place_room import Step, origins, step_rooms
from .place_trunk import (
    anchors_under,
    attach_x,
    fan_roles,
    fan_side,
    in_row,
    loose_columns,
    tangled_trunks,
    trunk_constraints,
)
from .row_extent import grid_up, held
from .values import Finding

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from collections.abc import Set as AbstractSet

    from .flow_values import Cell, Fan
    from .pack import PlacedColumn
    from .place_env import PageEnv
    from .values import Box


class YCycleError(CoreError):
    """The y constraints of a page are cyclic: a ring left in stage 1, or a stage 5 foreign clearance against the hard order."""


def _footprint(env: PageEnv, cell: Cell) -> Box:
    return cell_footprint(env.syms[cell.sym], cell)


def _pin_y(env: PageEnv, cell: Cell, pin: str | None) -> int:
    return 0 if pin is None else pin_xy(env.syms[cell.sym], cell, pin)[1]


def _gap(env: PageEnv, above: Cell, below: Cell, room: int = 0) -> int:
    fa, fb = _footprint(env, above), _footprint(env, below)
    wire = env.options.wire_min
    pins = max(wire, room)
    by_box = _apart(env, above, below) if room > wire else fa.y + fa.h + wire - fb.y  # room for a wire: a free line between the footprints
    pa = pin_xy(env.syms[above.sym], above, above.bottom_pin)[1] if above.bottom_pin else fa.y + fa.h
    pb = _pin_y(env, below, below.top_pin) if below.top_pin else fb.y
    return grid_up(max(by_box, pa + pins - pb) + below.hold, env.options.wiring_grid)


def _same_symbol(g: Graph, pc: PlacedColumn, lane: int, index: int, cell: Cell) -> None:
    """A symbol that spans lanes (a three-pair device) is one node in y."""
    for lj in range(lane):
        for j, other in enumerate(pc.lanes[lj]):
            if other.sym == cell.sym:
                g.equal(cell_node(pc.id, lj, j), cell_node(pc.id, lane, index), 0)
                return


def stack_constraints(g: Graph, pc: PlacedColumn, env: PageEnv, rooms: Mapping[Step, int], *, rigid: bool) -> None:
    """Consecutive cells keep wire_min between footprints, `rooms` (else wire_min) between pins."""
    for li, cells in enumerate(pc.lanes):
        for i in range(1, len(cells)):
            a, b = cell_node(pc.id, li, i - 1), cell_node(pc.id, li, i)
            gap = _gap(env, cells[i - 1], cells[i], rooms.get((pc.id, li, i - 1), 0))
            if rigid:
                g.equal(a, b, gap)
            else:
                g.after(a, b, gap)
        for i, cell in enumerate(cells):
            _same_symbol(g, pc, li, i, cell)


_At = tuple[str, "Cell", "Box"]  # node, cell, body moved to its solved place


def _meeting(pc: PlacedColumn, env: PageEnv, y: Mapping[str, int]) -> list[tuple[_At, _At]]:
    """The cell pairs of two lanes where one's footprint meets the other's body or footprint at `y`; one lane's order is its stack's."""
    ats = []  # (lane index, footprint, (node, cell, body))
    for li, (lane, offset) in enumerate(zip(pc.lanes, pc.offsets, strict=True)):
        for i, cell in enumerate(lane):
            node, sym = cell_node(pc.id, li, i), env.syms[cell.sym]
            dx, dy = offset - cell_anchor(sym, cell)[0], y[node]
            body = moved(view_of(sym, cell.orient).body, dx, dy)
            ats.append((li, moved(_footprint(env, cell), dx, dy), (node, cell, body)))
    return [
        (a, b)
        for (a_lane, a_foot, a), (b_lane, b_foot, b) in combinations(ats, 2)
        if a_lane != b_lane and a[1].sym != b[1].sym and (overlaps(a_foot, b[2]) or overlaps(b_foot, a[2]) or overlaps(a_foot, b_foot))
    ]


def _apart(env: PageEnv, up: Cell, down: Cell) -> int:
    """The y from `up` to `down` that keeps wire_min and box_gap under the upper footprint."""
    u, d = _footprint(env, up), _footprint(env, down)
    return grid_up(u.y + u.h + env.options.wire_min + env.options.box_gap - d.y, env.options.wiring_grid)


def _binds_itself(pc: PlacedColumn, env: PageEnv, rooms: Mapping[Step, int]) -> bool:
    """True when rigid stacks, tied by a symbol that spans lanes, hold two meeting cells too near: the keep-out could not part them."""
    alone = Graph()
    stack_constraints(alone, pc, env, rooms, rigid=True)
    for li, lane in enumerate(pc.lanes):
        for i in range(len(lane)):
            alone.add(cell_node(pc.id, li, i))  # a lane of one cell has no edge
    if (y := alone.solve()) is None:
        return False
    held = [
        (a, b) if (a[2].y, a[0]) <= (b[2].y, b[0]) else (b, a) for a, b in _meeting(pc, env, y) if alone.uf.find(a[0])[0] == alone.uf.find(b[0])[0]
    ]
    near = [(up, down) for up, down in held if y[down[0]] - y[up[0]] < _apart(env, up[1], down[1])]
    if not near:
        return False
    lines = [{n for n, _ in line} for al in page_aligns(env) for line in al.lines]  # levelled cells stand side by side, with no order
    return any(not any(up[0] in line and down[0] in line for line in lines) for up, down in near)


def _keep_out(g: Graph, pc: PlacedColumn, env: PageEnv, y: Mapping[str, int], levels: Sequence[AbstractSet[str]]) -> None:
    """A cell whose footprint meets another lane's body or footprint stands over it or under it, never on it (R4006, R4009, R4628).

    The side is `g`'s order (the cell that reaches the other is above), else `y`, the stacks, rows and joins solved; the upper keeps wire_min
    and box_gap below its footprint. `levels` are the node sets an alignment levels: two cells on one stand side by side, with no order.
    """
    below = _below(g)
    for (a_node, a_cell, a_body), (b_node, b_cell, b_body) in _meeting(pc, env, y):
        if any(a_node in line and b_node in line for line in levels):
            continue
        ab, ba = (g.uf.find(q)[0] in _reachable(below, g.uf.find(p)[0]) for p, q in ((a_node, b_node), (b_node, a_node)))
        a_first = ab if ab != ba else (a_body.y, a_node) <= (b_body.y, b_node)
        up_node, up_cell, down_node, down_cell = (a_node, a_cell, b_node, b_cell) if a_first else (b_node, b_cell, a_node, a_cell)
        g.after(up_node, down_node, _apart(env, up_cell, down_cell))
        below[g.uf.find(up_node)[0]].add(g.uf.find(down_node)[0])


def join_constraints(g: Graph, env: PageEnv) -> None:
    """A folded parallel member stands with its head pin level with the pin its head join names.

    A flipped column carries the head end at its foot. A join with no net or no head pin only stands the member level with the cell (cell tops equal).
    """
    for column in env.flow.columns:
        pc = env.pcs.get(column.id)
        if pc is None:
            continue
        where = {c.sym: (li, i) for li, cells in enumerate(pc.lanes) for i, c in enumerate(cells)}
        for li, end in enumerate(column.heads):
            if end.is_join and end.pin is not None:
                lane, index = where[end.pin.sym]
                at = len(pc.lanes[li]) - 1 if pc.flipped else 0
                member, target = pc.lanes[li][at], pc.lanes[lane][index]
                head = member.bottom_pin if pc.flipped else member.top_pin
                level = end.net is not None and head is not None
                shift = _pin_y(env, target, end.pin.pin) - _pin_y(env, member, head) if level else 0
                g.equal(cell_node(pc.id, lane, index), cell_node(pc.id, li, at), shift)


def _held(g: Graph, r: int, node: str, extent_: tuple[int, int]) -> None:
    """A symbol's `extent` stays inside its row: below its top, above its foot."""
    g.after(f"row:{r}", node, extent_[0])
    g.after(node, f"foot:{r}", extent_[1])


def _row_boxes(env: PageEnv, r: int) -> list[str]:
    """The box symbols that stand in row r."""
    return [env.blocks[b].anchor or "" for b in env.plan.rows[r].blocks if env.blocks[b].holds_box]


def _row_constraints(g: Graph, r: int, env: PageEnv, rooms: Mapping[Step, int]) -> None:
    """Every cell's extent, hangings included, stays inside the row; the top keeps the headroom.

    A box wire from the row above bends in the gap between them: that gap holds its room, when that is more than row_gap.
    """
    pcs = [env.pcs[col] for col in env.plan.rows[r].columns]
    above = set(_row_boxes(env, r - 1)) if r else set()
    ends = [(pc.id, e.lane, -1) for pc in pcs for e in env.columns[pc.id].box_pins if not (e.foot or e.trunk) and e.pin.sym in above]
    g.after(f"row:{r}", f"foot:{r}", 0)  # a row under a touching box it shares an edge with still ends below its top: bands never overlap
    g.after(f"foot:{r}", f"row:{r + 1}", env.options.row_gap)
    if r:
        g.after(f"foot:{r - 1}", f"row:{r}", max((env.options.row_gap, *(rooms.get(k, 0) for k in ends))))
    for pc in pcs:
        for li, cells in enumerate(pc.lanes):
            for i, cell in enumerate(cells):
                _held(g, r, cell_node(pc.id, li, i), held(_footprint(env, cell), env.options))
    g.at_least(f"row:{r}", env.options.top_headroom)


def _box_held(g: Graph, r: int, env: PageEnv, box: str, extent_: tuple[int, int]) -> None:
    """`_held` for a box; a touching pair shares one edge (MATE-TOUCHING): the upper keeps no row gap, the lower only its row's foot."""
    touch = next((s for s in env.flow.stands if s.touch and box in (s.box, s.host) and s.box in env.syms and s.host in env.syms), None)
    node, lower, (above, below) = box_y_node(box), touch is not None and (box == touch.host) == touch.over, extent_
    if touch is not None and box == touch.box:  # the plug stands at its pins; the host keeps its row, where its wires are
        (mine, there), (own, theirs) = ({p.id: p for p in env.syms[s].pins} for s in (touch.box, touch.host or "")), touch.wires[0]
        mate, pin = there[there[theirs].mating or theirs], mine[own]
        pin = mine[pin.mating or own] if pin.side == mate.side else pin  # the box meets the mating edge with its other one
        g.equal(box_y_node(touch.host or ""), node, mate.dy - pin.dy)
        below = pin.dy if touch.over else below  # over its host its row ends at the shared edge
    if not lower:
        g.after(f"row:{r}", node, above)
    g.after(node, f"foot:{r}", below - (env.options.row_gap if touch and not lower else 0))


def _holding_lanes(env: PageEnv, pc: PlacedColumn, *, above: bool) -> Sequence[int]:
    """The lanes that may hold the box: not one whose end cell hangs on a trunk the column's other side feeds, behind that trunk."""
    behind: set[int] = set()
    for fan in env.flow.fans:
        drivers, legs = fan_roles(env, fan)
        near, far = (drivers, legs) if above else (legs, drivers)
        if any(a.column == pc.id for a in far):
            ends = ((a.lane, a.cell) for a in near if a.column == pc.id)
            behind |= {li for li, i in ends if (len(pc.lanes[li]) - 1 - i if pc.flipped else i) == (len(pc.lanes[li]) - 1 if above else 0)}
    lanes = range(len(pc.lanes))
    return [li for li in lanes if li not in behind] or lanes


def _alone_y(pc: PlacedColumn, env: PageEnv, rooms: Mapping[Step, int], *, rigid: bool) -> Mapping[str, int]:
    """The y of one column's cells solved on its own; joined lanes are level, not independent."""
    alone = Graph()
    stack_constraints(alone, pc, env, rooms, rigid=rigid)
    join_constraints(alone, env)
    y: dict[str, int] = alone.solve() or {}
    return y


def _attach_y(g: Graph, pc: PlacedColumn, env: PageEnv, rooms: Mapping[Step, int], hang: tuple[bool, bool]) -> None:
    """An attached column hangs box_gap under the box's S edge, or stands over its N edge: every lane's end cell clears the box.

    `hang` is (above, slack): a `slack` column hangs at least that far, a trunk of a foreign fan runs between it and the box.
    The box is held to the holding lane whose end cell reaches it first (lane 0 when they end on one cell); the others keep at least their gap.
    """
    above, slack = hang
    box = env.attach[pc.id][0]
    body, fp = env.syms[box].body, env.syms[box].footprint
    # a jog or join between the end cell and the box bends in this gap
    room = max((rooms.get((pc.id, li, len(lane) - 1 if above else -1), 0) for li, lane in enumerate(pc.lanes)), default=0)
    shifts = [
        fp.y - max(gap, room) - dy
        if above
        else body.y + body.h + grid_up(max(gap + fp.y + fp.h - body.y - body.h, room), env.options.wiring_grid) - dy
        for lane in pc.lanes
        for c in (lane[-1 if above else 0],)
        for dy in (_pin_y(env, c, c.bottom_pin if above else c.top_pin),)
        for gap in (_box_gap(env, c, above=above, dy=dy),)
    ]
    nodes = [cell_node(pc.id, li, len(lane) - 1 if above else 0) for li, lane in enumerate(pc.lanes)]
    y = _alone_y(pc, env, rooms, rigid=above)
    edge = (max if above else min)(_holding_lanes(env, pc, above=above), key=lambda li: y.get(nodes[li], 0) - shifts[li])
    for li, (node, shift) in enumerate(zip(nodes, shifts, strict=True)):
        if li == edge and (above or not slack):
            g.equal(box_y_node(box), node, shift)
        else:
            g.after(*((node, box_y_node(box), -shift) if above else (box_y_node(box), node, shift)))


def _box_gap(env: PageEnv, cell: Cell, *, above: bool, dy: int) -> int:
    """box_gap, or the reach of the cell's keep-out or its footprint, hangings included."""
    view = view_of(env.syms[cell.sym], cell.orient)
    hard = reach(dy, [Keep("", union(view.body, view.keepout), KeepKind.KEEPOUT, cell.sym)], "below" if above else "above", 0)
    foot = reach(dy, [Keep("", _footprint(env, cell), KeepKind.FOOTPRINT, cell.sym)], "below" if above else "above", 0)
    return max(env.options.box_gap, hard, foot)


def _row_graph(g: Graph, r: int, env: PageEnv, rooms: Mapping[Step, int], free: tuple[AbstractSet[str], ...]) -> None:
    """`free` holds the loose columns, then the attached columns that hang at least wire_min."""
    (loose, slack), row = free, env.plan.rows[r]
    _row_constraints(g, r, env, rooms)
    for col in row.columns:
        above = col in env.attach and box_edge(env.blocks, row, *env.attach[col][:2]) == env.options.card_edges[0]
        stack_constraints(g, env.pcs[col], env, rooms, rigid=above and col not in loose and not _binds_itself(env.pcs[col], env, rooms))
        if col in env.attach:
            _attach_y(g, env.pcs[col], env, rooms, (above, col in slack or any(b.trunk for b in env.columns[col].box_pins)))
    for box in _row_boxes(env, r):
        above, below = held(env.syms[box].footprint, env.options)
        room = annex_room(env.problem.annexes, box)  # the annex cards stand in the band, as place_span's hull counts them
        _box_held(g, r, env, box, (above + room, below + room))


def _y_graph(
    env: PageEnv,
    spans: Sequence[Span],
    give: tuple[AbstractSet[str], ...],
    rooms: Mapping[Step, int],
) -> tuple[Graph, frozenset[str], frozenset[str]]:
    """The page graph, the trunks with a leg refused, and the trunks at a level edge.

    `give` holds the tangled trunks, then the attached columns that hang at least wire_min.
    """
    g, (tangled, slack) = Graph(), give
    free = (loose_columns(env, tangled), slack)
    for r in range(len(env.plan.rows)):
        _row_graph(g, r, env, rooms, free)
    join_constraints(g, env)
    if (solved := g.solve()) is None:  # the stacks, rows and joins alone are cyclic: no order to keep out of
        raise YCycleError(_cycle_text(env, g))
    refused = frozenset[str]().union(*(trunk_constraints(g, f, env, tangled) for f in _trunked(env)))  # before the keep-out, which reads their order
    levels = [{n for n, _ in line} for al in page_aligns(env, g) for line in al.lines]
    for pc in env.pcs.values():
        _keep_out(g, pc, env, solved, levels)
    return g, refused, trunk_levels(g, spans, env.options)


def _spans(env: PageEnv, x: Mapping[str, int]) -> list[Span]:
    """Each fan's x span per row, from the x of its attachments on that row's trunk (`in_row`; a box pin with no card is skipped)."""
    out: list[Span] = []
    at = origins(env, x)
    for fan in _trunked(env):
        roles, side = fan_roles(env, fan), fan_side(env, fan)
        for r in range(len(env.plan.rows)):
            stood = [[(v, a.pin.sym) for a in role if in_row(env, fan, a, r) and (v := attach_x(env, x, at, a)) is not None] for role in roles]
            drivers, legs = (tuple(v for v, _ in role) for role in stood)
            if drivers or legs:
                xs = (*drivers, *legs)
                left, right = end_widths(env.refs, env.plan, (fan,), r, env.options)
                lo, hi = min(xs) - left, max(xs) + right
                ends = tuple(sym for _, sym in stood[1])
                stub = stub_room(env.refs, env.plan, [fan], r, env.options)
                arrow = max(arrow_room(env.refs, env.plan, [fan], [fan], (r, env.options)), stub)
                above = arrow_room(env.refs, env.plan, [fan], [], (r, env.options))
                out.append(Span(fan.id, r, lo, hi, fan.lanes, side, env.pitches[fan.id], drivers, legs, arrow, above, ends))
    return out


def _settle(env: PageEnv, spans: Sequence[Span], rooms: Mapping[Step, int]) -> tuple[frozenset[str], frozenset[str]]:
    """Rebuild with each newly found tangled trunk until none is new; (tangled, refused)."""
    tangled: frozenset[str] = frozenset[str]()
    refused: frozenset[str] = frozenset[str]()
    while True:
        g, round_refused, lowered = _y_graph(env, spans, (tangled, frozenset()), rooms)
        refused |= round_refused
        found = round_refused | lowered | tangled_trunks(g)
        if found <= tangled:
            return tangled, refused
        tangled |= found


def _loosened(env: PageEnv, trunks: AbstractSet[str]) -> list[Finding]:
    text = "{}: leg alignment contradicts the stacks; dropped, the legs hang loose under the trunk"
    return [Finding("ALIGN_DROPPED", text.format(t), env.plan.page, t) for t in sorted(trunks, key=natural_key)]


def _cycle_text(env: PageEnv, base: Graph) -> str:
    """Name the symbols of the ring (their problem keys), its edge chain, and the fix."""
    symbols, edges = ring(env, base)
    keys = ", ".join(sorted(symbols, key=natural_key)) or "none found"
    return f"cyclic y constraints through symbols {keys}: the heights of this row close a ring; ring edges: {'; '.join(edges)}"


def _larger(jogs: Mapping[Step, int], flags: Mapping[Step, int]) -> dict[Step, int]:
    """Each pair of cells keeps the larger y step of its jogs and of the flags between its pins."""
    return {k: max(jogs.get(k, 0), flags.get(k, 0)) for k in jogs.keys() | flags.keys()}


def _steps(env: PageEnv, x: Mapping[str, int], spans: Sequence[Span]) -> dict[Step, int]:
    """The y steps: a foot join with no row of its own is levelled with the jogs of its step (R456), the page solved once without it."""
    flags = pair_steps(env)
    first = _larger(step_rooms(env, x), flags)
    g, _, _ = _y_graph(env, spans, (frozenset(), frozenset()), first)
    solved = accept(g, page_aligns(env, g))
    return _larger(step_rooms(env, x, solved.y), flags) if solved else first


def _with_spans(env: PageEnv, x: Mapping[str, int]) -> tuple[PageEnv, list[Span]]:
    """The env that knows which anchored pins each trunk runs over, and the spans."""
    spans = _spans(env, x)
    return replace(env, under=anchors_under(env, x, spans)), spans


def place_y(env: PageEnv, x: Mapping[str, int]) -> tuple[dict[str, int], tuple[Finding, ...]]:
    """The y of every cell, box, row and trunk node of the page, and the alignments dropped.

    Raises YCycleError (a CoreError) when the stacks, trunks and foreign clearances are cyclic.
    """
    env, spans = _with_spans(env, x)
    rooms = _steps(env, x, spans)
    tangled, refused = _settle(env, spans, rooms)
    base, _, _ = _y_graph(env, spans, (tangled, frozenset()), rooms)
    pushed = clear_foreign(base, env, x, spans)
    result = accept(base, page_aligns(env, base))
    slack = {c for c in env.attach if any(n.startswith(f"cell:{c}:") for n in pushed)}
    if result is None:  # a push the classes refuse: its trunk hangs its legs loose, a pushed attached column hangs at least wire_min
        base, _, _ = _y_graph(env, spans, (tangled | tangled_trunks(base), slack), rooms)
        clear_foreign(base, env, x, spans)
        result = accept(base, page_aligns(env, base))
    if result is None:
        raise YCycleError(_cycle_text(env, base))
    findings = (*_loosened(env, refused), *(Finding("ALIGN_DROPPED", a.note, env.plan.page, a.subject) for a in result.dropped))
    return result.y, findings


def _trunked(env: PageEnv) -> list[Fan]:
    """The fans that get a trunk: a row-cut TAG fan is wrapped by routing instead (layout-0529)."""
    return [f for f in env.flow.fans if f.id not in env.row_tags]
