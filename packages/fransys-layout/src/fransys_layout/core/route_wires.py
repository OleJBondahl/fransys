"""Stage 6 wires of a column: lane wires, chain hops, box wires, joins and jogs nested by E6."""

from __future__ import annotations

from collections import defaultdict
from itertools import pairwise
from typing import TYPE_CHECKING

from fransys_model.kernel import natural_key

from .clearance import KeepKind, Own, pin_points, room
from .errors import CoreError
from .flow_values import hop_wires, lane_pair
from .geometry import stair_room
from .intervals import levels
from .jog_rows import bend_rows, taken_rows
from .net_keys import net_of_key
from .outputs import Refused, Wire
from .route_bend import bend_side
from .route_env import Drawn, Jog, body_hit, hard_keeps, own_syms, pin_point, pin_side, z_wire
from .sides import step_out
from .unionfind import UnionFind
from .values import Box, Finding, PinRef

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from typing import NoReturn

    from .clearance import Keep
    from .flow_values import BoxEnd, Cell, Column, End
    from .jog_rows import Taken
    from .route_env import RouteEnv
    from .values import XY


def _pair(env: RouteEnv, net: str, a: PinRef, b: PinRef) -> Drawn | None:
    """The wire between two placed pins, or None when either is not placed.

    Straight on a shared x, or a shared y of pins not both facing one of N and S; else a jog, nested later with its neighbours.
    """
    pa, pb = pin_point(env, a.sym, a.pin), pin_point(env, b.sym, b.pin)
    if pa is None or pb is None:
        return None
    one_way = pin_side(env, a.sym, a.pin) == pin_side(env, b.sym, b.pin) in ("N", "S")  # a flat run would cross the pins between
    if pa[0] == pb[0] or (pa[1] == pb[1] and not one_way):
        return Drawn(wires=(Wire(net, env.page, (pa, pb), "straight"),))
    top, bottom = (pa, pb) if pa[1] <= pb[1] else (pb, pa)
    return Drawn(jogs=(Jog(net, top, bottom, ends=(a, b)),))


def _box_pair(env: RouteEnv, net: str, box: PinRef, cell: PinRef) -> Drawn | None:
    """A box pin's wire to a cell pin below it: long on the box's pin column, in by the pin's side.

    A jog nested from the top would run its long vertical on the lane's own pin column, through
    the lane's cells (SHORTS-ROUTE, layout-0381). A path that meets any body is a jog between the two pins instead (R7501).
    """
    pb, pc = pin_point(env, box.sym, box.pin), pin_point(env, cell.sym, cell.pin)
    placed = env.placed.get(cell.sym)
    side = None if placed is None else env.sides.get((cell.sym, cell.pin, placed.orient))
    if pb is None or pc is None or side not in ("N", "S") or pb[0] == pc[0] or pb[1] >= min(pc[1], step_out(side, *pc, env.options.wiring_grid)[1]):
        return _pair(env, net, box, cell)
    stub = step_out(side, *pc, env.options.wiring_grid)
    x = _column_clear_of_bodies(env, pb, pc, stub[1])
    turn = pb[1] + env.options.wiring_grid  # one grid down the pin's own column: the jog never runs along the box's outline
    points = (pb, (pb[0], turn), (x, turn), (x, stub[1]), stub, pc) if x != pb[0] else (pb, (x, stub[1]), stub, pc)
    if body_hit(env, net, points):  # the guard excepts a wire's own symbols, so none would reroute it
        return _pair(env, net, box, cell)
    if x == pb[0] and stub[1] < pc[1]:  # the cell pin is entered from above
        return Drawn(jogs=(Jog(net, pb, pc, ends=(box, cell), from_foot=True),))
    return Drawn(wires=(Wire(net, env.page, points, "straight"),))


def _column_clear_of_bodies(env: RouteEnv, pb: XY, pc: XY, bottom: int) -> int:
    """The x of the long vertical: the box pin's column, moved one grid past each body outline it would lie on (R1146, layout-0480)."""
    bodies, x = tuple(k for k in hard_keeps(env) if k.kind == KeepKind.BODY), pb[0]
    while hit := room(Box(x, pb[1], 0, bottom - pb[1]), bodies, own=Own(wire=((pb, pc), pin_points(env.placed)))):
        x = hit[0].box.x + hit[0].box.w + env.options.wiring_grid
    return x


def _refused(text: str) -> NoReturn:
    """A cell, pin or net the placement and the flow disagree on: a bug upstream, never a lost wire."""
    raise CoreError(text)


def _dropped(env: RouteEnv, col: Column, i: int, cells: tuple[Cell, Cell], why: str) -> Drawn:
    """A finding for two consecutive cells that get no wire (R324): the cells and the cause."""
    a, b = cells
    text = f"cells {a.sym} and {b.sym} of lane {i} in column {col.id}: {why}, so no wire is drawn between them"
    return Drawn(findings=(Finding("LANE_WIRE_DROPPED", text, env.page, a.sym),))


def _between(env: RouteEnv, col: Column, i: int, cells: tuple[Cell, Cell]) -> Drawn:
    """The wire between two consecutive cells of lane i, joined at their facing pins."""
    a, b = cells
    if isinstance(pins := lane_pair(a, b, env.net_of), str):
        if pins != "different nets":
            return _dropped(env, col, i, cells, f"has {pins}")
        return _refused(
            f"cells {a.sym} and {b.sym} of lane {i} in column {col.id} are on different nets at {a.bottom_pin} and {b.top_pin}, "
            "so no wire is drawn between them: put both pins on one net"
        )
    if (net := env.net_of[pins[0]], *pins) in env.dealt:
        return Drawn()  # the fan's trunk draws this connection (R1519)
    return _pair(env, net, *pins) or Drawn()


def _lane(env: RouteEnv, col: Column, i: int) -> Drawn:
    """Consecutive cells of lane i; a cell that is not on the page is a finding."""
    gone = [c.sym for c in col.lanes[i].cells if c.sym not in env.placed]
    if gone:
        text = (
            f"lane {i} of column {col.id} has no placed cell for {', '.join(gone)}, so none of "
            "its wires is drawn: stage 5 must place every cell of a lane on one page; report "
            "the column"
        )
        return _refused(text)
    out = Drawn()
    for cells in pairwise(col.lanes[i].cells):
        if frozenset((cells[0].sym, cells[1].sym)) not in env.joined:  # a join the router draws is no lane wire (layout-0482)
            out += _between(env, col, i, cells)
    return out


def _box_wire(env: RouteEnv, col: Column, end: BoxEnd) -> Drawn:
    """The wire from an attached box pin to the lane's first (head) or last (foot) cell pin."""
    i, box, head = end.lane, end.pin, not end.foot
    if i >= len(col.lanes):
        return _refused(f"column {col.id} has a box end for no lane: {i}")
    cells = col.lanes[i].cells
    cell = cells[0] if head else cells[-1]
    pin = cell.top_pin if head else cell.bottom_pin
    if cell.sym not in env.placed:
        return Drawn()  # the lane's own finding names it
    net = env.net_of.get(box)
    if pin is None or net is None or env.net_of.get(PinRef(cell.sym, pin)) != net:
        text = (
            f"box {box.sym} pin {box.pin} shares no net with a pin of lane {i} in column "
            f"{col.id}, so no wire is drawn from it: wire it to a pin of that lane's end cell"
        )
        return _refused(text)
    if net in env.referenced and box.sym not in env.placed:
        return Drawn()  # a spilled column's box stands on another page: the tag pair is the join
    return _box_pair(env, net, box, PinRef(cell.sym, pin)) or _refused(f"box {box.sym} is not placed in this set; place it or cut its net")


def _end_wires(env: RouteEnv, col: Column) -> Drawn:
    """The wires of the ends: a box pin's wire to its lane."""
    out = Drawn()
    for end in col.box_pins:
        if not end.trunk:
            out += _box_wire(env, col, end)
    return out


def _hops(env: RouteEnv, col: Column) -> Drawn:
    """Every other net of a chain hop, from the pin on the box above to the pin on the box below."""
    out = Drawn()
    for _, a, b, net, pa, pb in hop_wires(col, env.net_of, env.net_pins):
        drawn = _pair(env, net, pa, pb) if pa and pb else None
        out += drawn or _refused(f"net {net} has no placed pin on both {a.sym} and {b.sym}; wire the hop")
    return out


def lane_wires(env: RouteEnv, col: Column) -> Drawn:
    """A column's wires: between consecutive cells, to box pins, along chain hops."""
    out = Drawn()
    for i in range(len(col.lanes)):
        out += _lane(env, col, i)
    return out + _end_wires(env, col) + _hops(env, col)


def _join_end(env: RouteEnv, col: Column, lane: int, which: tuple[int, End, str]) -> Drawn:
    """A member lane's join: a Z-wire nested with the jogs, level pins included (E6, R2287)."""
    third, end, pin = which
    cell = col.lanes[lane].cells[0 if third == 1 else -1]
    a = pin_point(env, end.pin.sym, end.pin.pin) if end.pin else None
    m = pin_point(env, cell.sym, pin)
    if a is None or m is None or end.net is None or end.pin is None:
        return _refused(f"join of column {col.id} lane {lane}: pin gone")
    top, bottom = (a, m) if a[1] < m[1] else (m, a)
    return Drawn(jogs=(Jog(end.net, top, bottom, "join", source_top=top is m, ends=(end.pin, PinRef(cell.sym, pin))),))


def join_wires(env: RouteEnv, col: Column) -> Drawn:
    """Each folded member lane is wired, at head and foot, to the pin its join End names.

    A join with no net only stands the lane level with that pin's cell: no wire is drawn.
    """
    out = Drawn()
    for i, lane in enumerate(col.lanes):
        head, foot = lane.cells[0], lane.cells[-1]
        for third, end, pin in ((1, col.heads[i], head.top_pin), (2, col.feet[i], foot.bottom_pin)):
            if end.is_join and pin is not None and end.net is not None:
                out += _join_end(env, col, i, (third, end, pin))
    return out


def _rows(env: RouteEnv, key: tuple[int, int, bool, int], count: int, *, from_foot: bool = False) -> list[int]:
    """The y of each bend row a stair may take, nearest the pins first: between them, or beyond the two pins that face away from it.

    Beyond them a row keeps one step inside the content box, as an A* lane does (PAGE).
    """
    y0, y1, _, side = key
    grid, area = env.options.wiring_grid, env.area
    if side == 0:
        start, step = (y1, -grid) if from_foot else (y0, grid)  # from_foot: nearest the lower pin first (a box pin's wire)
        return [start + step * (r + 1) for r in range(stair_room(y0, y1, grid))]
    reach = count if area is None else (area.h - y1 if side > 0 else y0) // grid - 1
    return [(y1 if side > 0 else y0) + side * grid * (r + 1) for r in range(reach)]


def _stair(env: RouteEnv, side: int, members: Sequence[Jog], held: tuple[Sequence[Taken], Sequence[Keep]]) -> Drawn:
    """One stair of jogs and joins shifting the same way: one pin level, or between the pins levels that share a top or a bottom (E6).

    Nearest the top first: the end furthest along the shift turns highest, by source x, then by
    destination x; spans that do not overlap share a level. Same-facing pins bend beyond them (layout-0541).
    """
    left = members[0].bottom[0] < members[0].top[0]
    taken, keeps = held
    from_foot = members[0].from_foot  # the long run stays on the box pin's column, so the order and the rows turn over
    ordered = sorted(
        members,
        key=lambda j: (*((j.source_x, j.dest_x) if side == 0 else (abs(j.top[0] - j.bottom[0]), j.source_x)), natural_key(j.net)),
        reverse=(side == 0 and not left) != from_foot,
    )
    ys = _rows(env, (min(j.top[1] for j in ordered), max(j.bottom[1] for j in ordered), left, side), len(ordered), from_foot=from_foot)
    spans = [(min(j.top[0], j.bottom[0]), max(j.top[0], j.bottom[0])) for j in ordered]
    level = levels(spans, range(len(ordered)), [j.net if j.drawn_as == "join" else str(k) for k, j in enumerate(ordered)])
    by_level = [
        [(*s, own_syms(env, net_of_key(j.net), j.net), (j.top, j.bottom), j.net) for k, s, j in zip(level, spans, ordered, strict=True) if k == n]
        for n in range(max(level) + 1)
    ]
    rows = bend_rows(ys, by_level, taken, (keeps, pin_points(env.placed), side == 0), grid=env.options.wiring_grid)
    at = [rows[k].pop(0) for k in level]  # by_level keeps the order of `ordered`
    kept = [(row, j) for row, j in zip(at, ordered, strict=True) if row is not None]
    laid = [(j, z_wire(j.net, env.page, (j.top, j.bottom), ys[row], j.drawn_as)) for row, j in kept]
    hit = [
        body_hit(env, w.net, w.points) is not None for _, w in laid
    ]  # a Z through any body, its own pins' too, is the router's loss, not a drawn wire (R1290 ii, layout-0541)
    refused = [j for row, j in zip(at, ordered, strict=True) if row is None] + [j for (j, _), h in zip(laid, hit, strict=True) if h]
    return Drawn(  # from_foot: no free row keeps the row next above its pin, and the guard reroutes it
        wires=tuple(w for (_, w), h in zip(laid, hit, strict=True) if not h)
        + tuple(z_wire(j.net, env.page, (j.top, j.bottom), ys[0]) for j in refused if from_foot),
        lost=tuple(Refused(j.net, j.ends) for j in refused if not from_foot),
    )


def _stairs(groups: Mapping[tuple[int, int, bool, int, bool], Sequence[Jog]]) -> dict[tuple[str, bool, int, bool], list[Jog]]:
    """The jogs of each stair, in laying order: between the pins, groups that share a top or a bottom level are one (R7401)."""
    shared, stairs = UnionFind(), defaultdict[tuple[str, bool, int, bool], list[Jog]](list)
    names = {k: (f"top {k[0]} {k[2]}", f"bottom {k[1]} {k[2]}") if k[3] == 0 and not k[4] else (str(k), str(k)) for k in groups}
    for top, bottom in names.values():  # a from_foot jog's refused row is its stair's first: keep it on its own levels
        shared.union(top, bottom)
    for key in groups:
        stairs[(shared.find(names[key][0])[0], *key[2:])] += groups[key]
    return stairs


def nest_jogs(env: RouteEnv, jogs: Sequence[Jog], taken: Sequence[Taken] = (), keeps: Sequence[Keep] = ()) -> Drawn:
    """E6: jogs that shift one way nest, between the pins also where they share one level; the outermost source turns highest.

    A bend row on a `taken` run, a jog's end point (R1520) or a `keeps` footprint moves to the next free row (R428).
    Pins facing away from each other are lost to the loop (layout-0541).
    """
    groups: dict[tuple[int, int, bool, int, bool], list[Jog]] = defaultdict(list)
    out = Drawn()
    for j in jogs:
        if (side := bend_side(env, j)) is None:
            out += Drawn(lost=(Refused(j.net, j.ends),))
        else:
            groups[(j.top[1], j.bottom[1], j.bottom[0] < j.top[0], side, j.from_foot)].append(j)
    held = [*taken, *((p[1], p[0], p[0]) for j in jogs for p in (j.top, j.bottom))]
    for (_, _, side, _), members in _stairs({k: groups[k] for k in sorted(groups)}).items():
        laid = _stair(env, side, members, (held, keeps))
        held += taken_rows([s for w in laid.wires for s in pairwise(w.points)])
        out += laid
    return out
