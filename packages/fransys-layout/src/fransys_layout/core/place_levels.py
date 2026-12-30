"""Stage 5, y: trunks of one row that overlap in x take distinct levels."""

from __future__ import annotations

from collections import defaultdict
from itertools import combinations, permutations
from typing import TYPE_CHECKING, NamedTuple

from .band import arrow_hang, lane_offset, trunk_room
from .intervals import levels
from .place_trunk import trunk_node

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from collections.abc import Set as AbstractSet

    from .constraints import Graph
    from .values import Options

EXACT_LIMIT = 7


class Span(NamedTuple):
    """One fan's trunk in one row once x is solved: extent, depth, side and the x of each end."""

    fan: str
    row: int
    x0: int
    x1: int
    lanes: int
    side: str
    pitch: int  # the y between two lanes (`lane_step`)
    drivers: tuple[int, ...] = ()
    legs: tuple[int, ...] = ()
    arrow: int = 0
    above: int = 0  # what its marker takes over the line; a tag or a stub hangs down
    ends: tuple[str, ...] = ()


def trunk_levels(g: Graph, spans: Sequence[Span], options: Options) -> frozenset[str]:
    """Overlapping trunks of one row take distinct levels, the order that crosses least.

    A trunk the stacks hold above another stays above it; each pair gets a depth edge.
    Returns the trunks at such an edge: their legs hang loose, so a row of terminals can level.
    """
    below, lowered = _below(g), set[str]()
    for group in _groups(spans):
        order = _level_order(g, below, group)
        level = levels([(s.x0, s.x1) for s in order], range(len(order)))
        for i, upper in enumerate(order):
            for j in range(i + 1, len(order)):
                if level[j] > level[i] and _overlap(upper, order[j]):
                    a, b = trunk_node(upper.fan, upper.row), trunk_node(order[j].fan, order[j].row)
                    hang = arrow_hang(upper.lanes, options.wiring_grid, upper.arrow)
                    under = trunk_room(upper.lanes, options.wiring_grid, hang, pitch=upper.pitch)[1]
                    g.after(a, b, max(under, lane_offset(upper.lanes - 1, upper.pitch) + order[j].above))
                    below[g.uf.find(a)[0]].add(g.uf.find(b)[0])
                    lowered |= {a, b}
    return frozenset(lowered)


def _groups(spans: Sequence[Span]) -> list[list[Span]]:
    """The trunks of one row that overlap in a chain, each group leftmost first."""
    groups: list[list[Span]] = []
    right = 0
    for s in sorted(spans, key=lambda s: (s.row, s.x0)):
        if groups and groups[-1][0].row == s.row and s.x0 <= right:
            groups[-1].append(s)
            right = max(right, s.x1)
        else:
            groups.append([s])
            right = s.x1
    return groups


def _overlap(a: Span, b: Span) -> bool:
    """Whether two trunks of one row meet in x."""
    return a.x0 <= b.x1 and b.x0 <= a.x1


def _drop_cost(upper: Span, lower: Span) -> int:
    """The crossings with `upper` above `lower`: its legs drop through lower, lower's drivers up."""
    legs = sum(lower.x0 < x < lower.x1 for x in upper.legs)
    return legs + sum(upper.x0 < x < upper.x1 for x in lower.drivers)


def _level_order(g: Graph, below: Mapping[str, AbstractSet[str]], group: Sequence[Span]) -> Sequence[Span]:
    """The group's trunks from the top level down: fewest crossings, ties leftmost highest."""
    n = len(group)
    if n == 1:
        return group
    cost = [[_drop_cost(a, b) for b in group] for a in group]
    classes = [g.uf.find(trunk_node(s.fan, s.row))[0] for s in group]
    reach = _side_reach(below, group, classes)
    held = [[classes[i] != classes[j] and classes[j] in reach[i] for j in range(n)] for i in range(n)]
    ranked = _exact_order(cost, held) if n <= EXACT_LIMIT else _greedy_order(cost, held)
    if not any(s.drivers for s in group):
        ranked = _fewer_levels(group, cost, held, ranked)
    return [group[i] for i in ranked]


def _side_reach(below: Mapping[str, AbstractSet[str]], group: Sequence[Span], classes: Sequence[str]) -> list[set[str]]:
    """The classes each trunk stands over: the stacks', plus an above-side trunk over a below-side one it overlaps unless that closes a ring."""
    reach = [_reachable(below, c) for c in classes]
    sided = defaultdict(set, below)
    for i, a in enumerate(group):
        over = {classes[j] for j, b in enumerate(group) if a.side == "above" != b.side and _overlap(a, b) and classes[i] not in reach[j]}
        sided[classes[i]] = sided[classes[i]] | over
    closed = [_reachable(sided, c) for c in classes]
    ring = any(c != d and c in s and d in r for (c, r), (d, s) in combinations(zip(classes, closed, strict=True), 2))
    return reach if ring else closed


def _fewer_levels(group: Sequence[Span], cost: Sequence[Sequence[int]], held: Sequence[Sequence[bool]], ranked: Sequence[int]) -> Sequence[int]:
    """A row of hung legs only: trunks that do not overlap share a level, so the boxes under them stand level.

    Not when that crosses more, breaks a held order, or runs a trunk over a symbol that hangs only from higher levels (no lane).
    """
    level: list[int] = []
    for s in group:
        taken = {level[i] for i, o in enumerate(group[: len(level)]) if o.x1 >= s.x0}
        level.append(next(k for k in range(len(group)) if k not in taken))
    shared = sorted(range(len(group)), key=lambda i: (level[i], i))
    hung = [(sym, x, at) for s, at in zip(group, level, strict=True) for sym, x in zip(s.ends, s.legs, strict=True)]
    low = {sym: max(at for other, _, at in hung if other == sym) for sym, _, _ in hung}
    walled = any(at > low[sym] and t.x0 < x < t.x1 for t, at in zip(group, level, strict=True) for sym, x, _ in hung)
    if walled or any(held[b][a] for a, b in combinations(shared, 2)):
        return ranked
    crossed = [sum(cost[a][b] for a, b in combinations(order, 2)) for order in (shared, ranked)]
    return shared if crossed[0] <= crossed[1] else ranked


def _exact_order(cost: Sequence[Sequence[int]], held: Sequence[Sequence[bool]]) -> tuple[int, ...]:
    """The first of the cheapest orders, trunks numbered leftmost first; held[i][j]: i above j."""
    best, best_cost = tuple(range(len(cost))), None
    for perm in permutations(range(len(cost))):
        pairs = list(combinations(perm, 2))
        if any(held[b][a] for a, b in pairs):
            continue
        total = sum(cost[a][b] for a, b in pairs)
        if best_cost is None or total < best_cost:
            best, best_cost = perm, total
    return best


def _greedy_order(cost: Sequence[Sequence[int]], held: Sequence[Sequence[bool]]) -> list[int]:
    """Insert the trunks in the group's order (leftmost first), each where it adds the fewest crossings."""
    order: list[int] = []
    for n in range(len(cost)):
        slots: list[int] = [p for p in range(len(order) + 1) if not any(held[n][m] for m in order[:p]) and not any(held[m][n] for m in order[p:])]
        use: list[int] = slots or [len(order)]
        order.insert(min(_insertion(cost, order, n, p) for p in use)[2], n)
    return order


def _insertion(cost: Sequence[Sequence[int]], order: Sequence[int], n: int, p: int) -> tuple[int, int, int]:
    """What trunk n adds at slot p of `order`: crossings, then inversions, then p."""
    above, under = order[:p], order[p:]
    crossings = sum(cost[m][n] for m in above) + sum(cost[n][m] for m in under)
    return crossings, sum(m > n for m in above) + sum(m < n for m in under), p


def _below(g: Graph) -> defaultdict[str, set[str]]:
    """The class each class has an edge to, as Graph.solve sees the edges."""
    out: defaultdict[str, set[str]] = defaultdict(set)
    for a, b, _ in g.edges:
        ra, rb = g.uf.find(a)[0], g.uf.find(b)[0]
        if ra != rb:
            out[ra].add(rb)
    return out


def _reachable(below: Mapping[str, AbstractSet[str]], start: str) -> set[str]:
    """The classes edges lead to from `start`, itself included."""
    seen, todo = {start}, [start]
    while todo:
        for nxt in below[todo.pop()]:
            if nxt not in seen:
                seen.add(nxt)
                todo.append(nxt)
    return seen
