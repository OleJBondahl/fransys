"""Stage 6 A*: detours, bends, blocked cells and the cost of crossing another net."""

from __future__ import annotations

import heapq
from dataclasses import dataclass, replace
from itertools import pairwise, takewhile
from typing import TYPE_CHECKING, TypeVar

import pytest
from options_fixtures import core_options

from fransys_layout.core import Box, Options, Side
from fransys_layout.core.errors import CoreError
from fransys_layout.core.occupancy import Occupancy
from fransys_layout.core.route_astar import Leg, anchor, astar
from fransys_layout.core.route_tree import end_anchors

from .route_fixtures import link_env

if TYPE_CHECKING:
    from collections.abc import Sequence

STEP = 8
OPTIONS = core_options()


# The reference: a plain Dijkstra over (cell, axis) from the raw generated data, with the blocking rules R391/R535/R472 written again
# here on purpose; it never calls Occupancy.blocked, crossing or foreign, so it cannot share their bugs. Labels are (cost, crossings), R643.
XY = tuple[int, int]
T = TypeVar("T")
Label = tuple[int, int]


@dataclass(frozen=True)
class Case:
    """Raw data of one search: boxes (cell -> owners), admitted cells, wires (cell -> (net, axis)), port ends, and the leg."""

    cols: int
    rows: int
    boxes: dict[XY, frozenset[str]]
    admitted: dict[XY, set[tuple[str, str]]]
    wires: dict[XY, list[tuple[str, str]]]
    ends: dict[XY, list[str]]
    runs: list[tuple[str, XY, XY]]
    loose: list[XY]
    leg: Leg
    options: Options
    share: int
    history: dict[tuple[XY, str], int]

    def grid(self) -> Occupancy:
        grid = Occupancy(self.cols, self.rows, STEP, share_cost=self.share)
        for cell, owners in self.boxes.items():
            grid.mark_box(Box(cell[0] * STEP, cell[1] * STEP, STEP, STEP), owners)
        for cell, pairs in self.admitted.items():
            for owner, net in pairs:
                grid.admit(cell, owner, net)
        for net, a, b in self.runs:
            grid.mark_wire(net, [(a[0] * STEP, a[1] * STEP), (b[0] * STEP, b[1] * STEP)])
        for cell in self.loose:
            grid.mark_end("x", (cell[0] * STEP, cell[1] * STEP))
        for (cell, axis), amount in self.history.items():
            grid.add_history(cell, axis, amount)
        return grid


def _foreign(case: Case, cell: XY) -> bool:
    return any(n != case.leg.net for n, _ in case.wires.get(cell, []))


def _blocked(case: Case, nxt: XY, axis: str) -> bool:
    """A box nobody on the leg owns or admits, another net's end or same-axis wire (hard), or a port end (soft)."""
    leg, net = case.leg, case.leg.net
    owners = case.boxes.get(nxt)
    if owners is not None and not owners & leg.own and not any((o, net) in case.admitted.get(nxt, ()) for o in leg.own):
        return True
    marks = case.wires.get(nxt, [])
    other_ends = [n for n in case.ends.get(nxt, []) if n != net]
    if case.share:
        return any(n not in {m for m, _ in marks} for n in other_ends)
    return bool(other_ends) or any(n != net and a == axis for n, a in marks)


def _enter(case: Case, cell: XY, arrived: str, nxt: XY, axis: str) -> Label | None:
    """Cost and crossings of one step into nxt, or None when it is illegal (the router's rules, from the raw data)."""
    leg, net = case.leg, case.leg.net
    marks = case.wires.get(nxt, [])
    crossing = sum(1 for n, a in marks if n != net and a != axis)
    turn = bool(arrived) and _foreign(case, cell) and axis != arrived
    if not (0 <= nxt[0] < case.cols and 0 <= nxt[1] < case.rows) or (turn and not case.share):
        return None
    price = STEP + case.history.get((nxt, axis), 0) + (case.share if turn else 0)
    if nxt in leg.free or nxt == leg.goal or nxt in leg.targets:
        if _foreign(case, nxt) and not case.share:
            return None
        price += case.share if _foreign(case, nxt) else 0
        if nxt in leg.free:
            return price, crossing
    if _blocked(case, nxt, axis):
        return None
    present = sum(1 for n, a in marks if n != net and a == axis)
    contested = present + sum(1 for n in case.ends.get(nxt, []) if n != net)
    return price + case.options.crossing_penalty * crossing + case.share * contested, crossing


def reference(case: Case) -> Label | None:
    """The optimum (cost, crossings) from start to any goal, or None."""
    leg = case.leg
    if any(n != leg.net for n, _ in case.wires.get(leg.start, [])) and not case.share:
        return None
    goals = {leg.goal, *leg.targets}
    best: dict[tuple[XY, str], Label] = {}
    heap: list[tuple[int, int, XY, str]] = [(0, 0, leg.start, "")]
    while heap:
        cost, crossed, cell, arrived = heapq.heappop(heap)
        if cell in goals:
            return cost, crossed
        if best.get((cell, arrived), (1 << 60, 0)) < (cost, crossed):
            continue
        for dx, dy, axis in ((1, 0, "h"), (-1, 0, "h"), (0, 1, "v"), (0, -1, "v")):
            nxt = (cell[0] + dx, cell[1] + dy)
            step = _enter(case, cell, arrived, nxt, axis)
            if step is None:
                continue
            bend = case.options.bend_penalty if arrived and arrived != axis else 0
            label = (cost + step[0] + bend, crossed + step[1])
            if label < best.get((nxt, axis), (1 << 60, 0)):
                best[nxt, axis] = label
                heapq.heappush(heap, (*label, nxt, axis))
    return None


def path_label(case: Case, path: tuple[XY, ...]) -> Label:
    """Legality and (cost, crossings) of a returned path, from its cells alone; asserts it starts, steps and ends legally."""
    assert path[0] == case.leg.start
    assert path[-1] in {case.leg.goal, *case.leg.targets}
    cost = crossed = 0
    arrived = ""
    for a, b in pairwise(path):
        assert abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1
        axis = "h" if a[1] == b[1] else "v"
        step = _enter(case, a, arrived, b, axis)
        assert step is not None, f"illegal step {a} -> {b}"
        cost += step[0] + (case.options.bend_penalty if arrived and arrived != axis else 0)
        crossed += step[1]
        arrived = axis
    return cost, crossed


class Lcg:
    """A reproducible stream for test maps: a 64-bit linear congruential generator."""

    def __init__(self, seed: int) -> None:
        self.state = seed * 2654435761 + 1

    def below(self, n: int) -> int:
        self.state = (self.state * 6364136223846793005 + 1442695040888963407) % (1 << 64)
        return (self.state >> 33) % n

    def randint(self, lo: int, hi: int) -> int:
        return lo + self.below(hi - lo + 1)

    def random(self) -> float:
        return self.below(1000) / 1000

    def choice(self, items: Sequence[T]) -> T:
        return items[self.below(len(items))]

    def sample(self, items: Sequence[T], k: int) -> list[T]:
        pool = list(items)
        return [pool.pop(self.below(len(pool))) for _ in range(k)]


def make_case(seed: int, *, soft: bool) -> Case:
    """A small random map: boxes (some owned or admitted), foreign wires and ends, free cells, tree targets."""
    rng = Lcg(seed)
    cols, rows = rng.randint(3, 12), rng.randint(3, 9)
    cells = [(x, y) for x in range(cols) for y in range(rows)]
    boxes = {c: frozenset({"s"}) if rng.random() < 0.1 else frozenset() for c in cells if rng.random() < rng.choice((0, 0.1, 0.25))}
    start, goal = rng.sample(cells, 2)
    wires: dict[XY, list[tuple[str, str]]] = {}
    ends: dict[XY, list[str]] = {}
    runs = []
    for _ in range(rng.randint(1, 8)):
        (x, y), axis, net = rng.choice(cells), rng.choice("hv"), rng.choice(("x", "y"))
        line = ((x + i, y) if axis == "h" else (x, y + i) for i in range(rng.randint(2, 7)))
        run = list(takewhile(lambda c: c in cells and c not in boxes, line))
        if len(run) > 1:
            runs.append((net, run[0], run[-1]))
            ends.setdefault(run[0], []).append(net)
            ends.setdefault(run[-1], []).append(net)
            for c in run:
                wires.setdefault(c, []).append((net, axis))
    loose = rng.sample(cells, rng.randint(0, 2))
    for c in loose:
        ends.setdefault(c, []).append("x")
    admitted = {c: {("s", "n")} for c in boxes if not boxes[c] and rng.random() < 0.1}
    options = replace(OPTIONS, bend_penalty=rng.choice((1, 9, 19)), crossing_penalty=rng.choice((1, 9, 17, 34, 64)))
    leg = Leg(
        "n",
        start,
        goal,
        frozenset(rng.sample(cells, rng.randint(0, 1))),
        frozenset(rng.sample(cells, rng.choice((0, 0, 2)))),
        frozenset({"s"}) if rng.random() < 0.5 else frozenset(),
    )
    history = {(c, rng.choice("hv")): rng.randint(1, 30) for c in rng.sample(cells, 3)} if soft else {}
    return Case(cols, rows, boxes, admitted, wires, ends, runs, loose, leg, options, rng.choice((1, 10, 40)) if soft else 0, history)


@pytest.mark.parametrize("soft", [False, True], ids=["hard", "soft"])
def test_the_search_equals_a_reference_dijkstra_on_small_random_maps(*, soft: bool) -> None:
    """Reachability, legality and (cost, crossings) equal a plain Dijkstra on 1000 maps (R3230, tier 1)."""
    reached = crossed = unreachable = 0
    for seed in range(1000):
        case = make_case(seed, soft=soft)
        path = astar(case.grid(), case.leg, case.options)
        expected = reference(case)
        assert (path is None) == (expected is None), f"seed {seed}: reachability"
        if path is None:
            unreachable += 1
            continue
        assert path_label(case, path) == expected, f"seed {seed}: cost and crossings"
        reached += 1
        crossed += expected[1] > 0
    assert unreachable >= 30
    assert crossed >= 40
    assert reached >= 200


def test_the_search_stays_on_the_map() -> None:
    grid = Occupancy(3, 3, STEP)
    assert (
        astar(
            grid,
            Leg("n", (0, 0), (5, 0)),
            OPTIONS,
        )
        is None
    )


def test_a_soft_round_turns_on_another_nets_wire_and_a_hard_one_does_not() -> None:
    def run(share_cost: int) -> tuple[tuple[int, int], ...] | None:
        grid = Occupancy(3, 2, STEP)
        grid.mark_box(Box(STEP, STEP, STEP, STEP))
        grid.mark_wire("x", ((16, -8), (16, 0)))  # a wire in cell (2, 0)
        grid.unmark_wire("x", ((16, 0),))  # with no end there
        grid.share_cost = share_cost
        return astar(grid, Leg("n", (0, 0), (2, 1)), OPTIONS)

    assert run(0) is None
    assert run(1) == ((0, 0), (1, 0), (2, 0), (2, 1))


@pytest.mark.rule("ROUTING")
@pytest.mark.parametrize(("goal", "bend", "cross"), [((6, 2), 1, 34), ((6, 2), 9, 50), ((6, 2), 19, 70), ((6, 3), 1, 17), ((6, 3), 9, 25)])
def test_at_an_exact_tie_the_path_with_fewer_crossings_wins(goal: tuple[int, int], bend: int, cross: int) -> None:
    """The crossing price equals the detour over the wire's end: the path that crosses nothing wins (R643)."""
    grid = Occupancy(8, 6, STEP)
    grid.mark_wire("o", [(24, 8), (24, 24)])
    options = replace(
        OPTIONS,
        crossing_penalty=cross,
        bend_penalty=bend,
    )
    path = astar(grid, Leg("n", (0, 2), goal), options)
    assert path is not None
    assert sum(grid.crossing(c, "h", "n") for c in path) == 0


@pytest.mark.rule("ROUTING")
@pytest.mark.parametrize(("side", "last"), [("S", (632, 456)), ("N", (632, 368))])
def test_a_pin_leaves_through_its_own_side_not_the_nearest_footprint_edge(side: Side, last: tuple[int, int]) -> None:
    """KI-776: the pin at y 408 stands 32 below the footprint top and 40 above its bottom; an S pin still leaves south."""
    assert anchor((632, 408), Box(584, 376, 136, 72), STEP, side)[-1] == last


def test_a_pin_with_no_side_in_the_table_is_refused() -> None:
    """The anchor takes its side from `RouteEnv.sides` and falls back on nothing."""
    env = link_env({"a": (40, 40, "N"), "b": (120, 40, "N")}, {"n": ("a", "b")})
    assert end_anchors(env, env.cross_links[0])
    with pytest.raises(CoreError, match="has no side"):
        end_anchors(replace(env, sides={}), env.cross_links[0])


def test_a_search_from_and_to_cells_off_the_grid_wraps_no_index() -> None:
    """x*rows+y never aliases: an off-grid start is expanded by its coordinates, an off-grid goal only steers (R391)."""
    grid = Occupancy(4, 4, STEP)
    assert astar(grid, Leg("n", (1, -1), (1, 2)), OPTIONS) == ((1, -1), (1, 0), (1, 1), (1, 2))
    assert astar(grid, Leg("n", (0, 0), (2, 5)), OPTIONS) is None
    assert astar(grid, Leg("n", (1, 6), (1, 6)), OPTIONS) == ((1, 6),)
    path = astar(grid, Leg("n", (3, 0), (3, 4), targets=frozenset({(0, 0)})), OPTIONS)
    assert path == ((3, 0), (2, 0), (1, 0), (0, 0))
