"""Stage 6 cross-links: A* on the wiring grid with bend and crossing penalties.

Cells are grid units; `step` is `Options.wiring_grid`. A cell is blocked by a footprint, refused
along the axis another net already uses it on, and costs `crossing_penalty` across it. In a soft
round (`Occupancy.share_cost`) the wire rules of R391 are priced, not refused.
"""

import heapq
from collections import deque
from dataclasses import dataclass
from typing import TYPE_CHECKING

from .values import XY, Box, Options
lazy from .occupancy import Occupancy

if TYPE_CHECKING:
    from collections.abc import Sequence
    from collections.abc import Set as AbstractSet

    from .values import Side

INF = 1 << 60
MOVES = ((1, 0, "h"), (-1, 0, "h"), (0, 1, "v"), (0, -1, "v"))
State = tuple[XY, str]
Trail = tuple[XY, "Trail"] | None
Entry = tuple[int, int, int, XY, str, Trail]


@dataclass(frozen=True, slots=True)
class Leg:
    """One search: net, start and goal cells; `free` cells are enterable though blocked.

    `targets` are further goal cells (the net's tree); `own` are the symbols whose port cell it
    may enter. `turn_on_foreign` lifts R391: the path may turn on another net's wire.
    """

    net: str
    start: XY
    goal: XY
    free: AbstractSet[XY] = frozenset()
    targets: AbstractSet[XY] = frozenset()
    own: frozenset[str] = frozenset()
    turn_on_foreign: bool = False
    apart: bool = False  # the path keeps off its own net's wires but at its free cells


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


def _step_cost(grid: Occupancy, leg: Leg, cell: XY, axis: str, options: Options) -> tuple[int, int] | None:
    """The step's price and its crossings, or None when the cell is blocked, or an end or the goal would lie on another net's wire."""
    net, soft = leg.net, grid.share_cost
    price = grid.step + grid.history.get((cell, axis), 0)
    probe = grid.probe(cell, axis, net)
    if leg.apart and cell not in leg.free and grid.own(cell, net):
        return None
    if cell in leg.free or cell == leg.goal or cell in leg.targets:
        if probe.foreign:
            if not soft:
                return None
            price += soft
        if cell in leg.free:
            return price, probe.crossing
    if grid.walled(cell, net, leg.own) or probe.refuses(soft):
        return None
    return price + options.crossing_penalty * probe.crossing + soft * probe.contested, probe.crossing


def _inside(grid: Occupancy, cell: XY) -> bool:
    return 0 <= cell[0] < grid.cols and 0 <= cell[1] < grid.rows


def _moves(grid: Occupancy, leg: Leg, state: State, options: Options) -> list[tuple[XY, str, int, int]]:
    """Steps from a state; a path turns only off another net's wire (R391)."""
    cell, arrived = state
    on_foreign = bool(arrived) and not leg.turn_on_foreign and grid.foreign(cell, leg.net)
    out = []
    for dx, dy, axis in MOVES:
        nxt = (cell[0] + dx, cell[1] + dy)
        turn = on_foreign and axis != arrived
        if not _inside(grid, nxt) or (turn and not grid.share_cost):
            continue
        step = _step_cost(grid, leg, nxt, axis, options)
        if step is not None:
            out.append((nxt, axis, step[0] + (grid.share_cost if turn else 0), step[1]))
    return out


def astar(grid: Occupancy, leg: Leg, options: Options) -> tuple[XY, ...] | None:
    """Grid cells from start to goal, or None when no path exists; at equal cost, fewer crossings win (R643)."""
    if grid.foreign(leg.start, leg.net) and not grid.share_cost:
        return None
    best: dict[State, tuple[int, int]] = {}
    goals = {leg.goal, *leg.targets}
    heap: list[Entry] = [(0, 0, 0, leg.start, "", (leg.start, None))]
    while heap:
        node = heapq.heappop(heap)
        if node[3] in goals:
            return _unwind(node[5])
        if best.get((node[3], node[4]), (INF, 0)) < (node[2], node[1]):
            continue
        _expand(grid, leg, options, (goals, best, heap), node)
    return None


def _unwind(trail: Trail) -> tuple[XY, ...]:
    """The cells of a search path, start first, from its newest-first links."""
    out: deque[XY] = deque()
    while trail:
        out.appendleft(trail[0])
        trail = trail[1]
    return tuple(out)


def _expand(
    grid: Occupancy, leg: Leg, options: Options, search: tuple[AbstractSet[XY], dict[State, tuple[int, int]], list[Entry]], node: Entry
) -> None:
    """Queue every better move from one popped node, with its A* estimate to the nearest goal."""
    goals, best, heap = search
    _, crossed, g, cell, axis, trail = node
    for nxt, nxt_axis, cost, crossing in _moves(grid, leg, (cell, axis), options):
        bend = options.bend_penalty if axis and axis != nxt_axis else 0
        ng, nc = g + cost + bend, crossed + crossing
        if (ng, nc) < best.get((nxt, nxt_axis), (INF, 0)):
            best[(nxt, nxt_axis)] = (ng, nc)
            h = min(abs(c[0] - nxt[0]) + abs(c[1] - nxt[1]) for c in goals) * grid.step
            heapq.heappush(heap, (ng + h, nc, ng, nxt, nxt_axis, (nxt, trail)))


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
