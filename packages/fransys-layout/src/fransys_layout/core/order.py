"""Stage 3, column order (L6), design 4.3: the order of a block's columns that cuts interleaving.

A card keeps the pin order of its box pins and a chain-fixed block keeps its columns. Any other
block is ordered by a cost over its spans (the columns one fan or one cross-link touches):
interleaving span pairs, foreign columns inside a span's reach, columns between a cross-link's
ends. A median sweep and swaps of any two columns give an order first. Up to
`options.exact_order_limit` columns, branch and bound (`order_search`) then looks for a better one
and stops after `options.exact_order_nodes` nodes, so the answer is never worse than the sweep's.
The columns stand in rank order and rank wins every tie (R6163). A fan block puts its driver
first and a bundle's legs keep lane order. The stage reads no symbol kind and no id text.
"""

from __future__ import annotations

from dataclasses import replace
from itertools import pairwise
from typing import TYPE_CHECKING

from .blocks_card import pin_order
from .blocks_hints import unmet
from .cut_pack import left_pack
from .order_bare import Seating, seat_bare_cards
from .order_search import exact_search, order_cost

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

    from .flow_values import Block, BlockList, FlowGraph, Stand
    from .order_bare import HostKey
    from .order_search import Before, Span
    from .sym_values import Sym
    from .values import Options, PinRef, PlacementProblem

SWEEP_PASSES = 24
MIN_SPAN = 2  # a span of one column costs nothing
PAIR = 2  # a touching pair: the host and the one box on it


def order_blocks(blocks: BlockList, flow: FlowGraph, options: Options, problem: PlacementProblem, host_keys: Sequence[HostKey]) -> BlockList:
    """Every block with its columns ordered and each with no host of its own seated (layout-0288)."""
    ranks = id_ranks(flow, problem, blocks.blocks)
    ordered = replace(blocks, blocks=tuple(order_columns(b, flow, options, ranks) for b in blocks.blocks))
    seated = seat_bare_cards(ordered, flow, problem.symbols, host_keys, Seating(ranks, sheet=problem.hints.sheet_call))
    was, now = (unmet(x.blocks, problem.hints, flow.columns) for x in (ordered, seated))
    if held := frozenset(n for p in now if p not in was for side in p for n in side):  # one more seating, never a third (R7282)
        again = seat_bare_cards(ordered, flow, problem.symbols, host_keys, Seating(ranks, held, sheet=problem.hints.sheet_call))
        seated = again if len(unmet(again.blocks, problem.hints, flow.columns)) < len(now) else seated
    return _stand_hung(seated, flow, problem, options)


def _stand_hung(unit: BlockList, flow: FlowGraph, problem: PlacementProblem, options: Options) -> BlockList:
    """Each hung box's card right before (over) or after (under) its host's block, in host pin order.

    A card with no column has no pin edges: a hung box and its host get them, so their pins move with the wires.
    """
    on = [s for s in flow.stands if s.kind == "on-pins"]
    wired = {s.box for s in on} | {s.host for s in on}
    syms = {s.id: s for s in problem.symbols}
    edged = (_with_edges(b, syms) if b.anchor in wired and not b.pin_edges else b for b in unit.blocks)
    unit = replace(unit, blocks=tuple(edged))
    cards = {b.anchor: b for b in unit.blocks if b.anchor in {s.box for s in on}}

    chains = [_chain(b, on, cards) for b in unit.blocks if b.anchor not in cards]
    if over := {s.box: s.over for s in on if s.touch}:
        chains = _touching_rows(chains, over, _widths(unit, flow, problem, options), (problem.area.w - 2 * options.margin.w, problem.tight))
    return replace(unit, blocks=tuple(b for c in chains for b in c))


def _widths(unit: BlockList, flow: FlowGraph, problem: PlacementProblem, options: Options) -> dict[str, int]:
    """Per block id its width and one column gap, from the pack's own lead and tail."""
    packed = left_pack(unit, flow, problem, options)
    ends = {b.id: [packed[c] for c in b.columns or (b.anchor or "",) if c in packed] for b in unit.blocks}
    return {i: e[-1].at + e[-1].tail - e[0].at + e[0].lead + options.column_gap_min for i, e in ends.items() if e}


def _touching_rows(chains: Sequence[list[Block]], over: Mapping[str, bool], widths: Mapping[str, int], room: tuple[int, int]) -> list[list[Block]]:
    """Neighbouring touching pairs, while their wider halves fit one row: the upper halves, then the lower (MATE-TOUCHING)."""
    page, tight = room
    runs: list[list[list[Block]]] = []
    side, used = None, 0
    for chain in chains:
        mine = next((over[a] for b in chain if (a := b.anchor or "") in over), None) if len(chain) == PAIR else None
        width = max(widths.get(b.id, 0) for b in chain)
        if mine is None or mine != side or used + width * (tight + 1) > page:
            runs.append([])
            used = 0
        runs[-1].append(chain)
        side, used = mine, used + width
    rows = (([b for row in zip(*run, strict=True) for b in row], run[0][0].id if len(run) > 1 else None) for run in runs)
    return [[replace(b, run=name) for b in blocks] for blocks, name in rows]


def _chain(b: Block, on: Sequence[Stand], cards: Mapping[str, Block]) -> list[Block]:
    """`b` with the cards standing over and under it, and theirs."""
    mine = [s for s in on if s.host == b.anchor and s.box in cards]
    over, under = ([c for s in mine if s.over is side for c in _chain(cards[s.box], on, cards)] for side in (True, False))
    return [*over, b, *under]


def _with_edges(block: Block, symbols: Mapping[str, Sym]) -> Block:
    """The card with each pin on the edge it is drawn on, in the box's marking order."""
    sym = symbols[block.anchor or ""]
    side = {p.id: p.side for p in sym.pins}
    return replace(block, pin_edges=tuple((p, side[p]) for p in (sym.box.order if sym.box else ())))


def order_columns(block: Block, flow: FlowGraph, options: Options, ranks: Mapping[str, int]) -> Block:
    """A card keeps its pin order and a chain-fixed block its columns; the rest is searched. A tie goes by rank."""
    ranked = sorted(block.columns, key=lambda c: ranks[c])
    if block.holds_box:
        cols = pin_order(ranked, {c.id: c for c in flow.columns}, [p for p, _ in block.pin_edges])
    elif block.fixed_order:
        cols = list(block.columns)
    else:
        cols = _search(ranked, block, flow, options)
    return replace(block, columns=tuple(cols))


def _search(ranked: Sequence[str], block: Block, flow: FlowGraph, options: Options) -> list[str]:
    before = _precedence(ranked, block, flow, options)
    start = _extend(ranked, before)
    # a span of every column costs every order alike
    spans = [s for s in _spans(start, flow) if len(s[0]) < len(start)]
    if not spans:
        return start
    sweep = _sweep(start, spans, before)
    if len(start) > options.exact_order_limit:
        return sweep
    seed = (sweep, order_cost(sweep, spans))
    return exact_search(ranked, spans, before, seed, options.exact_order_nodes)


def _spans(cols: Sequence[str], flow: FlowGraph) -> list[Span]:
    here = set(cols)
    ends = [(f.drivers + f.legs) for f in flow.fans]
    found = [(frozenset(a.column for a in e if a.column in here), False) for e in ends]
    found += [(frozenset(a.column for a in x.ends if a.column in here), True) for x in flow.cross_links]
    return [s for s in found if len(s[0]) >= MIN_SPAN]


def _sweep(start: Sequence[str], spans: Sequence[Span], before: Before) -> list[str]:
    """Median passes between spans and columns, the best order kept, then swaps of two columns."""
    order = start
    best, best_cost = start, order_cost(start, spans)
    for _ in range(SWEEP_PASSES):
        nxt = _median_pass(order, spans, before)
        if nxt == order:
            break
        order = nxt
        cost = order_cost(order, spans)
        if cost < best_cost:
            best, best_cost = order, cost
    return _swap_pairs(best, spans, before)


def _median2(values: Sequence[int]) -> int:
    """Twice the median, so that halves stay integers."""
    v = sorted(values)
    return v[len(v) // 2] + v[(len(v) - 1) // 2]


def _median_pass(order: Sequence[str], spans: Sequence[Span], before: Before) -> list[str]:
    """Spans take the median place of their columns, then the columns of a span the median rank."""
    pos = {c: i for i, c in enumerate(order)}
    at = [sorted(pos[c] for c in members) for members, _ in spans]
    ranked = sorted(range(len(spans)), key=lambda s: (_median2(at[s]), at[s], s))
    rank = {s: r for r, s in enumerate(ranked)}
    held: dict[str, list[int]] = {}
    for s, (members, _) in enumerate(spans):
        for c in members:
            held.setdefault(c, []).append(rank[s])
    held_cols = (c for c in order if c in held)
    moved = iter(sorted(held_cols, key=lambda c: (_median2(held[c]), pos[c])))
    return _extend([next(moved) if c in held else c for c in order], before)


def _swap_pairs(order: Sequence[str], spans: Sequence[Span], before: Before) -> list[str]:
    """Swap any two columns while the cost falls: scan i < j, keep a swap that lowers it."""
    order, best = list(order), order_cost(order, spans)
    improved = True
    while improved:
        improved = False
        for i in range(len(order) - 1):
            for j in range(i + 1, len(order)):
                if not _swappable(order, i, j, before):
                    continue
                order[i], order[j] = order[j], order[i]
                cost = order_cost(order, spans)
                if cost < best:
                    best, improved = cost, True
                else:
                    order[i], order[j] = order[j], order[i]
    return order


def _swappable(order: Sequence[str], i: int, j: int, before: Before) -> bool:
    """Columns i < j may trade places: j is not held by i or by one between, nor i by those."""
    a, b = order[i], order[j]
    return a not in before[b] and all(a not in before[c] and c not in before[b] for c in order[i + 1 : j])


def _extend(order: Sequence[str], before: Before) -> list[str]:
    """The order with every column after its predecessors: each step takes the first free column."""
    out: list[str] = []
    placed: set[str] = set()
    rest = list(order)
    while rest:
        c = next((c for c in rest if before[c] <= placed), rest[0])
        rest.remove(c)
        out.append(c)
        placed.add(c)
    return out


def _precedence(cols: Sequence[str], block: Block, flow: FlowGraph, options: Options) -> Before:
    pairs = [*_driver_pairs(cols, block, flow, options), *_pole_pairs(cols, flow)]
    return {c: frozenset(a for a, b in pairs if b == c) for c in cols}


def _driver_pairs(cols: Sequence[str], block: Block, flow: FlowGraph, options: Options) -> list[tuple[str, str]]:
    """With `driver_first`, a fan block's driver column stands first, unless a leg of it stands elsewhere than under it.

    A fan whose legs in the block all stand in that column orders nothing; a leg outside the block is not under the driver.
    """
    if not options.driver_first:
        return []
    fan = next((f for f in flow.fans if f.id == block.fan), None)
    if fan is None:
        return []
    here = set(cols)
    first = next((a for a in fan.drivers if a.column in here), None)
    if first is None or any(a.column == first.column and (a.lane != first.lane or a.cell <= first.cell) for a in fan.legs):
        return []
    if here & {a.column for a in fan.legs} == {first.column}:
        return []
    return [(first.node, c) for c in cols if c != first.node]


def _pole_pairs(cols: Sequence[str], flow: FlowGraph) -> list[tuple[str, str]]:
    """A bundle's legs, one column each, keep the order the fan lists them in (lane order)."""
    here = set(cols)
    pairs: list[tuple[str, str]] = []
    for fan in flow.fans:
        legs = [a.column for a in fan.legs if a.column in here]
        if fan.bundled and len(set(legs)) == len(legs):
            pairs += list(pairwise(legs))
    return pairs


def sym_ranks(problem: PlacementProblem) -> dict[str, int]:
    """Each symbol's rank: never its id text (RANK-INVARIANCE R3)."""
    return {s.id: s.rank for s in problem.symbols}


def net_ranks(problem: PlacementProblem) -> dict[str, int]:
    """Each net's rank: its place in the nets in the order given, never its id text (R6163)."""
    return {n.id: i for i, n in enumerate(problem.nets)}


def id_ranks(flow: FlowGraph, problem: PlacementProblem, blocks: Iterable[Block] = ()) -> dict[str, int]:
    """Each symbol, column, fan and block id's rank (R6163, R6416).

    A column ranks as its first cell, a fan as its first net, a block as its anchor or first column.
    """
    ranks, nets = sym_ranks(problem), net_ranks(problem)
    ranks |= {c.id: ranks[c.lanes[0].cells[0].sym] for c in flow.columns} | {f.id: nets[f.nets[0]] for f in flow.fans}
    return ranks | {b.id: ranks[b.anchor or b.columns[0]] for b in blocks}


def pin_keys(problem: PlacementProblem) -> dict[PinRef, tuple[int, int]]:
    """Each pin's tie key: its symbol's rank, then its place among the pins of the nets in the order given."""
    ranks = sym_ranks(problem)
    return {p: (ranks[p.sym], i) for i, p in enumerate(dict.fromkeys(p for n in problem.nets for p in n.pins))}
