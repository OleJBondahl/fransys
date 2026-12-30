"""Stage 6 cross-links: A* on the wiring grid with bend and crossing penalties.

Cells are grid units; `step` is `Options.wiring_grid`. A cell is blocked by a footprint, refused
along the axis another net already uses it on, and costs `crossing_penalty` across it. In a soft
round (`Occupancy.share_cost`) the wire rules of R391 are priced, not refused.
"""

import heapq
from collections import deque
from dataclasses import dataclass
from typing import TYPE_CHECKING, NamedTuple

lazy from .occupancy import Occupancy

if TYPE_CHECKING:
    from collections.abc import Sequence
    from collections.abc import Set as AbstractSet

    from .values import XY, Box, Options, Side

START = -1  # the heap state of the start cell, which may lie off the grid; every other state is cell index * 3 + axis code


@dataclass(frozen=True, slots=True)
class Leg:
    """One search: net, start and goal cells; `free` cells are enterable though blocked.

    `targets` are further goal cells (the net's tree); `own` are the symbols whose port cell it
    may enter.
    """

    net: str
    start: XY
    goal: XY
    free: AbstractSet[XY] = frozenset()
    targets: AbstractSet[XY] = frozenset()
    own: frozenset[str] = frozenset()


def tidy(points: Sequence[XY]) -> tuple[XY, ...]:
    """Drop repeated points and the middle point of any straight run."""
    out: list[XY] = []
    for p in points:
        if out and p == out[-1]:
            continue
        if len(out) > 1 and (out[-2][0] == out[-1][0] == p[0] or out[-2][1] == out[-1][1] == p[1]):
            out.pop()
        out.append(p)
    return tuple(out)


def _tap_run(pin: XY, lead: XY, fp: Box, step: int) -> tuple[XY, ...]:
    """From a pin to its tap, one step along its own lead, then the tap row to the nearer footprint side (west, north on a tie)."""
    (px, py), (lx, ly) = pin, lead
    tap = (px + step * ((lx > px) - (lx < px)), py + step * ((ly > py) - (ly < py)))
    if lx != px:
        lo, hi = (fp.y // step - 1) * step, ((fp.y + fp.h) // step + 1) * step
        return tidy((pin, tap, (tap[0], lo if tap[1] - lo <= hi - tap[1] else hi)))
    lo, hi = (fp.x // step - 1) * step, ((fp.x + fp.w) // step + 1) * step
    return tidy((pin, tap, (lo if tap[0] - lo <= hi - tap[0] else hi, tap[1])))


def anchor(pin: XY, fp: Box, step: int, side: Side, lead: XY | None = None) -> tuple[XY, ...]:
    """From a pin to the grid point just outside the footprint edge on the pin's own `side`.

    The wire leaves along that edge's normal for at least one step, then steps to the grid. A*
    starts and ends at the last point. A pin given its tapped `lead` leaves by its tap (STAND-TAP).
    """
    if lead is not None:
        return _tap_run(pin, lead, fp, step)
    px, py = pin
    gx, gy = round(px / step) * step, round(py / step) * step
    if side == "S":
        gy = ((fp.y + fp.h) // step + 1) * step
    elif side == "N":
        gy = (fp.y // step - 1) * step
    elif side == "E":
        gx = ((fp.x + fp.w) // step + 1) * step
    else:
        gx = (fp.x // step - 1) * step
    corner = (px, gy) if side in "NS" else (gx, py)
    return tidy((pin, corner, (gx, gy)))


class Search(NamedTuple):
    """One leg as the kernel reads it: the grid's flat lists, the prices, and the leg's cells as indices."""

    cols: int
    rows: int
    step: int
    soft: int
    crossing_penalty: int
    bend_penalty: int
    marks: Sequence[tuple[tuple[int, int, int, int], ...] | None]
    walls: Sequence[frozenset[str] | None]
    toll: Sequence[int]
    me: int
    own: frozenset[str]
    passable: AbstractSet[int]
    free: AbstractSet[int]
    targets: AbstractSet[int]
    start: XY
    goals: AbstractSet[XY]


def astar(grid: Occupancy, leg: Leg, options: Options) -> tuple[XY, ...] | None:
    """Grid cells from start to goal, or None when no path exists; at equal cost, fewer crossings win (R643)."""
    if grid.foreign(leg.start, leg.net) and not grid.share_cost:
        return None
    goals = {leg.goal, *leg.targets}
    return _kernel(
        Search(
            cols=grid.cols,
            rows=grid.rows,
            step=grid.step,
            soft=grid.share_cost,
            crossing_penalty=options.crossing_penalty,
            bend_penalty=options.bend_penalty,
            marks=grid.marks,
            walls=grid.walls,
            toll=grid.toll,
            me=grid.ids.get(leg.net, -1),
            own=leg.own,
            passable=grid.passable(leg.net, leg.own),
            free={i for c in leg.free if (i := grid.index(c)) is not None},
            targets={i for c in goals if (i := grid.index(c)) is not None},
            start=leg.start,
            goals=goals,
        )
    )


def _kernel(search: Search) -> tuple[XY, ...] | None:
    """A* over (cell, axis) with local names only, one loop: a path turns only off another net's wire (R391).

    The heap key is (f, crossings, cost, state), so ties fall as (x, y, axis). A cell's goal distance is
    computed once, on its first visit.
    """
    cols, rows, step, soft, crossing_penalty, bend_penalty, marks, walls, toll, me, own, passable, free, targets, start, goals = search
    near: list[int | None] = [None] * (cols * rows)
    best: dict[int, tuple[int, int]] = {}
    trail: list[tuple[int, int]] = []
    heap: list[tuple[int, int, int, int, int]] = [(0, 0, 0, START, -1)]
    while heap:
        _, crossed, g, state, node = heapq.heappop(heap)
        if state == START:
            (x, y), arrived, here = start, 0, None
            if start in goals:
                return (start,)
        else:
            c, arrived = divmod(state, 3)
            if c in targets:
                return _unwind(trail, node, rows, start)
            if best[state] < (g, crossed):
                continue
            (x, y), here = divmod(c, rows), marks[c]
        on_foreign = False
        if arrived and here:
            for o, h, v, _ in here:
                if o != me and (h or v):
                    on_foreign = True
        for nx, ny, axis in ((x + 1, y, 1), (x - 1, y, 1), (x, y + 1, 2), (x, y - 1, 2)):
            if not (0 <= nx < cols and 0 <= ny < rows):
                continue
            turn = on_foreign and axis != arrived
            if turn and not soft:
                continue
            m = nx * rows + ny
            foreign = port_end = False
            along = across = ends = 0
            if there := marks[m]:
                for o, h, v, e in there:
                    if o != me:
                        wired = h or v
                        foreign = foreign or bool(wired)
                        port_end = port_end or (e > 0 and not wired)
                        along += h if axis == 1 else v
                        across += v if axis == 1 else h
                        ends += e
            price = step + toll[m * 3 + axis]
            unwalled = m in free
            if foreign and (unwalled or m in targets):
                if not soft:
                    continue
                price += soft
            if not unwalled:
                owners = walls[m]
                if owners is not None and not owners & own and m not in passable:
                    continue
                if port_end if soft else ends or along:
                    continue
                price += crossing_penalty * across + soft * (along + ends)
            if turn:
                price += soft
            label = (g + price + (bend_penalty if arrived and arrived != axis else 0), crossed + across)
            into = m * 3 + axis
            if (old := best.get(into)) is None or label < old:
                best[into] = label
                if (ahead := near[m]) is None:
                    ahead = near[m] = min(abs(gx - nx) + abs(gy - ny) for gx, gy in goals) * step
                trail.append((m, node))
                heapq.heappush(heap, (label[0] + ahead, label[1], label[0], into, len(trail) - 1))
    return None


def _unwind(trail: Sequence[tuple[int, int]], node: int, rows: int, start: XY) -> tuple[XY, ...]:
    """The cells of a search path, start first, from its parent links."""
    out: deque[XY] = deque()
    while node >= 0:
        link: tuple[int, int] = trail[node]
        out.appendleft(divmod(link[0], rows))
        node = link[1]
    return (start, *out)


def simplify(path: Sequence[XY], step: int) -> tuple[XY, ...]:
    """Grid cells to a polyline in G with only the corners kept."""
    pts = [(x * step, y * step) for x, y in path]
    out = [pts[0]]
    for a, b, c in zip(pts, pts[1:], pts[2:], strict=False):
        if (b[0] - a[0], b[1] - a[1]) != (c[0] - b[0], c[1] - b[1]):
            out.append(b)
    if len(pts) > 1:
        out.append(pts[-1])
    return tuple(out)
