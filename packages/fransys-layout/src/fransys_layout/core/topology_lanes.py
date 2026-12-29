"""Stage 1, part 4: chains that share a symbol become lanes of one column, offset by pin dx."""

from __future__ import annotations

from collections import Counter, defaultdict
from itertools import combinations, pairwise
from typing import TYPE_CHECKING

from .flow_values import Cell, facing
from .geometry import lane_extent, pin_xy
from .row_extent import grid_up
from .topology_chains import Facts, Node, cells_of, group_columns
from .topology_fans import LaneDraft
from .values import PinRef

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from .sym_values import Sym
    from .topology_elements import Elem
    from .topology_fans import Slot
    from .values import Options

Lane = tuple["Cell", ...]


def lanes_of(
    paths: tuple[tuple[Node, ...], ...],
    facts: Facts,
    options: Options,
    hubs: Mapping[PinRef, set[str]],
) -> tuple[list[LaneDraft], Slot, list[tuple[PinRef, PinRef]]]:
    """Chains sharing a symbol become lanes of one column, offset through the symbols they share.

    Also the joins whose cells have no pin facing each other, or one off the net, as the chain's own pins: a router's nets (layout-0482, R5523).
    `hubs` map a lane's end pin to the elements a fan deals beside it: their body reach keeps the lanes apart (R1208).
    """
    elems, syms, net_of = facts.elems, facts.syms, facts.net_of
    lanes: list[LaneDraft] = []
    slot: Slot = {}
    made: list[tuple[Cell, ...]] = []
    for path in paths:
        made.append(cells_of(path, elems, syms, options.flip_turn, {c.sym: c.orient for cells in made for c in cells}))
    joins = [
        (PinRef(elems[a.elem].sym, a.bottom or ""), PinRef(elems[b.elem].sym, b.top or ""))
        for path, cells in zip(paths, made, strict=True)
        for (a, b), (ca, cb) in zip(pairwise(path), pairwise(cells), strict=False)
        if not (pins := facing(ca, cb)) or not all(p in net_of for p in pins)
    ]

    for group in group_columns(paths, elems):
        cells = [made[i] for i in group]
        offsets = _offsets(cells, syms)
        order = sorted(range(len(group)), key=lambda k: offsets[k])
        reach = _reach([_dealt(paths[i], elems, hubs) for i in group], elems, syms)
        offsets = _clear(cells, offsets, syms, order, (reach, options.column_gap_min, options.wiring_grid))
        for index, k in enumerate(order):
            lane = LaneDraft(f"c:{cells[order[0]][0].sym}", index, list(cells[k]), offsets[k])
            lanes.append(lane)
            _claim(slot, lane, paths[group[k]][0], paths[group[k]][-1])
    return lanes, slot, joins


def _claim(slot: Slot, lane: LaneDraft, first: Node, last: Node) -> None:
    """A lane's head and foot take the net ends on the pins that stand there; a lone cell's end is either of its pins."""
    for node, pin, where in ((first, lane.cells[0].top_pin, "head"), (last, lane.cells[-1].bottom_pin, "foot")):
        pins = {node.top, node.bottom} if first is last else {node.top if where == "head" else node.bottom}
        if pin in pins and (pin is not None or first is not last):
            slot[(node.elem, pin or "")] = (lane, where)


def _dealt(path: tuple[Node, ...], elems: Mapping[str, Elem], hubs: Mapping[PinRef, set[str]]) -> set[str]:
    """The hubs a fan deals at the head and the foot of a lane's path."""
    head, foot = path[0], path[-1]
    return hubs.get(PinRef(elems[head.elem].sym, head.top or ""), set()) | hubs.get(PinRef(elems[foot.elem].sym, foot.bottom or ""), set())


def _reach(dealt: Sequence[set[str]], elems: Mapping[str, Elem], syms: Mapping[str, Sym]) -> list[tuple[int, int]]:
    """Per lane, the keep-out extent of the hubs it alone is dealt: a symbol two lanes are dealt (a pole box) stands once."""
    held = Counter(sym for lane in dealt for sym in {elems[e].sym for e in lane})
    return [
        lane_extent(syms, tuple(Cell(elems[e].sym, "R0", elems[e].n_pin, elems[e].s_pin) for e in lane if held[elems[e].sym] == 1), keepout=True)
        for lane in dealt
    ]


def _pin_dx(cells: Lane, sym: str, syms: Mapping[str, Sym]) -> int:
    """The lane's wire x against the origin of `sym`: the pin dx of the lane's first cell of it."""
    c = next(c for c in cells if c.sym == sym)
    return pin_xy(syms[c.sym], c, c.top_pin or c.bottom_pin or "")[0]


def _poled(sym: Sym) -> bool:
    """A pole box: some node joins two pins or more."""
    return any(len(n) > 1 for n in sym.nodes)


def _held(lanes: Sequence[Lane], syms: Mapping[str, Sym]) -> list[list[tuple[str, list[int]]]]:
    """Per lane, its symbols (pole boxes first, then top to bottom), each with every lane that holds it.

    Top to bottom: the symbol a lane's head feeds sets its pitch (KI-1141, R2666).
    """
    holders: dict[str, list[int]] = defaultdict(list)
    for i, lane in enumerate(lanes):
        for sym in {c.sym for c in lane}:
            holders[sym].append(i)
    firsts = [{s: i for i, s in enumerate(dict.fromkeys(c.sym for c in lane))} for lane in lanes]
    return [[(s, holders[s]) for s in sorted(first, key=lambda s: (not _poled(syms[s]), first[s]))] for first in firsts]


def _kinds(held: Sequence[Sequence[tuple[str, list[int]]]]) -> tuple[frozenset[str], dict[str, list[int]]]:
    """The hubs and the blocks among the symbols held by several lanes: a block's lanes are all held by a larger set (a pole box beside a hub)."""
    sets = {sym: others for lane in held for sym, others in lane if len(others) > 1}
    blocks = {sym: lanes for sym, lanes in sets.items() if any(len(other) > len(lanes) and set(lanes) <= set(other) for other in sets.values())}
    return frozenset(sets) - blocks.keys(), blocks


def _runs(lanes: Sequence[Lane], order: Sequence[int], hubs: frozenset[str]) -> dict[tuple[str, bool], list[tuple[int, Lane]]]:
    """The cells of each lane that are not a hub's, on one side of a hub, lanes in `order`: key (symbol, below), (lane, cells)."""
    runs: dict[tuple[str, bool], list[tuple[int, Lane]]] = defaultdict(list)
    for k in order:
        lane = lanes[k]
        key, run = (next((c.sym for c in lane if c.sym in hubs), ""), False), []
        for c in (*lane, None):
            if c is None or c.sym in hubs:
                if run:
                    runs[key].append((k, tuple(run)))
                key, run = (c.sym if c else "", True), []
            else:
                run.append(c)
    return runs


def _units(run: Sequence[tuple[int, Lane]], blocks: Mapping[str, list[int]]) -> list[tuple[list[int], int, Lane]]:
    """A run's pieces in lane order, each (lanes it moves, first lane, its cells): a block is one piece across its lanes, any other lane its own."""
    units: dict[str | int, tuple[list[int], int, Lane]] = {}
    for k, cells in run:
        key = next((c.sym for c in cells if c.sym in blocks), k)
        units.setdefault(key, (blocks.get(key, [k]), k, cells))
    return list(units.values())


def _clear(
    lanes: Sequence[Lane],
    offsets: Sequence[int],
    syms: Mapping[str, Sym],
    order: Sequence[int],
    clear: tuple[Sequence[tuple[int, int]], int, int],
) -> list[int]:
    """Push lanes (`order` is by offset) right, by whole `grid` cells, until their own cells beside one hub clear, keep-out to keep-out (0469).

    A block (one pole box's lanes) moves as one, by the push its first lane's cells need: the symbol stands where that lane puts it.
    Then a lane whose hub (a fan's end, its keep-out reach) overlaps the one before moves a `gap` from it; touching hubs stay (R1208, R5559).
    """
    at, (hub, gap, grid) = list(offsets), clear
    hubs, blocks = _kinds(_held(lanes, syms))
    for run in _runs(lanes, order, hubs).values():
        edge: int | None = None
        for moved, k, cells in _units(run, blocks):
            left, right = lane_extent(syms, cells, keepout=True)
            push = 0 if edge is None else grid_up(max(0, edge + gap - left - at[k]), grid)
            for m in moved:
                at[m] += push
            edge = at[k] + right if edge is None else max(edge, at[k] + right)
    at = _clear_wires(lanes, syms, order, at, (offsets, blocks, hubs, grid))
    edge = None
    for k in (k for k in order if any(hub[k])):
        at[k] += 0 if edge is None or at[k] + hub[k][0] >= edge else grid_up(edge + gap - hub[k][0] - at[k], grid)
        edge = at[k] + hub[k][1] if edge is None else max(edge, at[k] + hub[k][1])
    return at


def _clear_wires(
    lanes: Sequence[Lane],
    syms: Mapping[str, Sym],
    order: Sequence[int],
    start: Sequence[int],
    held: tuple[Sequence[int], Mapping[str, list[int]], frozenset[str], int],
) -> list[int]:
    """Push lanes right until no lane's own body meets another lane's wire: a wire is as much in the way as a body.

    A lane and every lane right of it move as one; no push parts the lanes of a pole box, which keeps their distance.
    At any height: y is solved after the lanes, so a body and a wire that share none are parted too.
    """
    at, (pins, blocks, hubs, grid) = list(start), held
    shared = hubs | blocks.keys()
    reach = [lane_extent(syms, tuple(c for c in lane if c.sym not in shared), keepout=True) for lane in lanes]
    for n, k in enumerate(order):
        if any(set(b) & set(order[:n]) and set(b) & set(order[n:]) for b in blocks.values()):
            continue
        need = [
            at[i] + max(reach[i][1], -reach[k][0]) + grid for i in order[:n] if pins[i] != pins[k] and max(reach[i][1], -reach[k][0]) >= at[k] - at[i]
        ]
        if need:
            push = grid_up(max(need) - at[k], grid)
            for m in order[n:]:
                at[m] += push
    return at


def _pole_block(held: Sequence[Sequence[tuple[str, list[int]]]]) -> list[int]:
    """The lanes of the topmost symbol two or more lanes hold, above as any lane lists it (R6503); no such symbol: none."""
    shared = [[(s, o) for s, o in lane if len(o) > 1] for lane in held]
    under = {s for lane in shared for s, _ in lane[1:]}
    return next((o for lane in shared for s, o in lane if s not in under), [])


def _beside(at: Mapping[int, int], block: Sequence[int], dx: Mapping[int, int], j: int, want: int) -> int:
    """`want`, but lane `j` off the pole block on a symbol two block lanes hold (PE) stands one pole pitch outside it.

    Its side is that of its own pin, `dx[j]`: walked from the symbol's own pitch it would stand between two poles (R6503).
    """
    theirs = [dx[b] for b in block if b in dx]
    if j in block or not theirs[1:] or not (gaps := [g for a, b in combinations(block, 2) if (g := abs(at[a] - at[b]))]):
        return want
    return max(at.values()) + min(gaps) if 2 * dx[j] >= min(theirs) + max(theirs) else min(at.values()) - min(gaps)


def _offsets(lanes: Sequence[Lane], syms: Mapping[str, Sym]) -> list[int]:
    """Each lane's wire x in one frame, from lane to lane over the symbols lanes share.

    A symbol stands once, so lane j is at lane i's x plus j's pin dx minus i's. The walk starts at the lanes of the topmost
    shared symbol (the pole block, a pole box first). The first path wins; another path's answer is ignored (other pin pitch).
    """
    held = _held(lanes, syms)
    block = _pole_block(held)
    at: dict[int, int] = {}
    for start in (*block[:1], *range(len(lanes))):
        queue = [] if start in at else [start]
        at.setdefault(start, 0)
        for i in queue:
            for sym, others in held[i]:
                dx = {k: _pin_dx(lanes[k], sym, syms) for k in others}
                for j in others:
                    if j not in at:
                        at[j] = _beside(at, block, dx, j, at[i] + dx[j] - dx[i])
                        queue.append(j)
    low = min(at.values())
    return [at[k] - low for k in range(len(lanes))]
