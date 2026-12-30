"""Stage 1, part 6: boxes joined box to box are one column of boxes (layout-0289; owner F1a).

A hop is a set of nets that each join one pin of one box to one pin of another box and no third
end. A chain is two or more boxes whose hops form a path; each box has the hop pins facing its
neighbours (head-edge pins toward the previous box, foot-edge toward the next) and no other net but an attachment to
a column. Its order is the run of a `Series` that holds its boxes (SERIES-PARALLEL SP3), else
from the end whose natural key sorts first; a path that faces only the other way round starts at
its other end. In any other shape, two-net boxes in series still stand as runs (`_series_runs`), and
the remaining nets are ordinary nets. A box wired to more parts than boxes is in no chain (layout-0695).
"""

from __future__ import annotations

from collections import Counter, defaultdict
from itertools import pairwise
from typing import TYPE_CHECKING

from fransys_model.kernel import UnionFind, natural_key

from .series_values import Series
from .topology_boxtree import BoxChain, HopFacts, box_lane, pin_on, tree_column, tree_of
from .topology_elements import NetEnd
from .topology_fans import LaneDraft, attached_pin

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from collections.abc import Set as AbstractSet

    from .series_values import SeriesPart
    from .sym_values import Sym
    from .topology_boxtree import Given, Made
    from .topology_chains import Ends
    from .values import Facts, Options, Side

PAIR = 2
MAX_NEIGHBOURS = 2
Pair = tuple[str, str]
Edges = tuple["Side", "Side"]  # Options.card_edges: the head edge, then the foot edge
Hops = dict[Pair, list[str]]
Runs = list[tuple[str, ...]]


def box_chains(
    ends: Ends, drawn: Mapping[str, Sym], options: Options, facts: Facts, cut: AbstractSet[str] = frozenset()
) -> tuple[Ends, list[LaneDraft]]:
    """The ends without the hop nets, and the lanes of each column of boxes.

    A column box's net to a column becomes a "chain" end, unless a third end leaves it by a cut net (no hop).
    `facts.series` orders: a whole tree of boxes stands as its tree (SP4), the rest in `_series_runs`; a `facts.hangs` box in none.
    """
    loose = _unhopped(ends, facts.connectors)
    hops, loose = _without_cards(_hops(loose, cut, frozenset(box for box, _ in facts.hangs)), loose)
    lanes: list[LaneDraft] = []
    boxes: set[str] = set()
    gone: set[str] = set()
    for comp in _components(hops):
        made = _column(comp, hops, (loose, drawn, options), facts.series)
        if made is not None:
            lanes += made[0]
            boxes |= set(comp)
            gone |= made[1]
    for chain in _series_runs(hops, boxes, ends, drawn, options.card_edges):
        lanes.append(box_lane(chain, ends))
        boxes |= set(chain.boxes)
        gone |= {n for hop in chain.hops for n in hop}
    return _without_hops(ends, boxes, gone), lanes


def _unhopped(ends: Ends, connectors: AbstractSet[str]) -> Ends:
    """The ends with each connector box's as a through end: a net to it is no hop but an attachment (R5572)."""
    return {n: tuple(NetEnd(e.net, e.elem, e.pin, "through") if e.pin.sym in connectors else e for e in es) for n, es in ends.items()}


def _without_cards(hops: Hops, ends: Ends) -> tuple[Hops, Ends]:
    """The hops and ends without the cards: a box with more pins wired to parts than to neighbour boxes (R7209)."""
    own = {n for nets in hops.values() for n in nets}
    wired = Counter((e.pin.sym, net in own) for net, es in ends.items() for e in es)
    kept = {pair: nets for pair, nets in hops.items() if all(wired[b, False] <= wired[b, True] for b in pair)}
    passed = own - {n for nets in kept.values() for n in nets}
    return kept, {n: es for n, es in ends.items() if n not in passed}


def _two_net_boxes(boxes: AbstractSet[str], ends: Ends, drawn: Mapping[str, Sym], edges: Edges) -> set[str]:
    """The ones of BOXES with two netted pins, one on each card edge: each has at most one box above and one below."""
    pins: dict[str, set[str]] = defaultdict(set)
    for e in (e for es in ends.values() for e in es if e.pin.sym in boxes):
        pins[e.pin.sym].add(e.pin.pin)
    return {box for box, on in pins.items() if len(on) == PAIR and {p.side for p in drawn[box].pins if p.id in on} == set(edges)}


def _series_runs(hops: Hops, placed: AbstractSet[str], ends: Ends, drawn: Mapping[str, Sym], edges: Edges) -> list[BoxChain]:
    """Each run of two or more two-net boxes in series, whatever its two ends wire; a closed loop opens before its first box."""
    boxes = [box for comp in _components(hops) for box in comp]
    two = _two_net_boxes(set(boxes) - placed, ends, drawn, edges)
    below = {
        up: (down, nets[0])
        for (a, b), nets in hops.items()
        if a in two and b in two and len(nets) == 1
        for up, down in ((a, b), (b, a))
        if _facing((up, down), hops, ends, drawn, edges)
    }
    under = {down for down, _ in below.values()}
    out, seen = list[BoxChain](), set[str]()
    starts = [box for box in boxes if box in below]
    for first in [b for b in starts if b not in under] + [b for b in starts if b in under]:
        run, nets = [first], []
        while run[-1] in below and below[run[-1]][0] not in run:
            down, net = below[run[-1]]
            run.append(down)
            nets.append((net,))
        if first not in seen:
            out.append(BoxChain(tuple(run), tuple(nets)))
            seen |= set(run)
    return out


def _column(comp: Sequence[str], hops: Hops, given: Given, series: Sequence[Series]) -> Made | None:
    """The lanes of the component's column and the hop nets they draw, or None when it is no column."""
    ends, drawn, options = given
    tree = tree_of(comp, series)
    if tree is not None:
        return None if _other_reason(comp, hops, ends) else tree_column(tree, _hop_facts(comp, hops, ends, drawn, options.card_edges), given)
    runs = series_runs(series)
    faces = _hop_facts(comp, hops, ends, drawn, options.card_edges).faces
    if _refused(comp, hops, (ends, runs), faces):
        return None
    chain = _chain(_facing_path(comp, hops, runs, faces), hops, ends, drawn)
    return [box_lane(chain, ends)], {n for hop in chain.hops for n in hop}


def chain_before(peers: Mapping[str, AbstractSet[str]], exits: Mapping[Pair, int], asked: AbstractSet[str | None]) -> tuple[dict[str, str], set[str]]:
    """Each box of a chain of four or more to the box before it, walked as a column's path is.

    It starts at the end whose hop pin is further right in its box. A chain with an `asked` box is not walked: the second set is its boxes.
    """
    hops: Hops = {_pair(a, b): [] for a, near in peers.items() for b in near}
    chains = [c for c in _components(hops) if len(c) > PAIR + 1 and _is_path(_neighbours(c, hops))]
    kept = {b for c in chains if not asked.isdisjoint(c) for b in c}
    walks = [(c, _path(c, hops, [])) for c in chains if c[0] not in kept]
    turned = [_path(c, hops, [], p[-1]) if exits[p[0], p[1]] < exits[p[-1], p[-2]] else p for c, p in walks]
    return {b: a for p in turned for a, b in pairwise(p)}, kept


def _is_path(near: Mapping[str, Sequence[str]]) -> bool:
    """True when no box has three neighbours and the boxes make no ring."""
    return all(len(v) <= MAX_NEIGHBOURS for v in near.values()) and any(len(v) < MAX_NEIGHBOURS for v in near.values())


def _pair(a: str, b: str) -> Pair:
    lo, hi = sorted((a, b), key=natural_key)
    return lo, hi


def _hops(ends: Ends, cut: AbstractSet[str], hung: AbstractSet[str]) -> Hops:
    """Box pair to the nets that join exactly those two boxes by one pin each and have no cut end."""
    out: Hops = defaultdict(list)
    for net in (n for n in ends if n not in cut):
        es = ends[net]
        syms = [e.pin.sym for e in es]
        if len(es) == PAIR and syms[0] != syms[1] and hung.isdisjoint(syms) and all(e.site == "boxpin" for e in es):
            out[_pair(syms[0], syms[1])].append(net)
    return out


def _components(hops: Hops) -> list[list[str]]:
    uf = UnionFind()
    for a, b in hops:
        uf.union(a, b)
    groups: dict[str, list[str]] = defaultdict(list)
    for box in sorted({x for pair in hops for x in pair}, key=natural_key):
        groups[uf.find(box)].append(box)
    return sorted(groups.values(), key=lambda g: natural_key(g[0]))


def _neighbours(comp: Sequence[str], hops: Hops) -> dict[str, list[str]]:
    near: dict[str, list[str]] = {b: [] for b in comp}
    for a, b in sorted(hops, key=lambda p: (natural_key(p[0]), natural_key(p[1]))):
        if a in near:
            near[a].append(b)
            near[b].append(a)
    return near


def series_runs(series: Sequence[SeriesPart]) -> Runs:
    """Each run of two or more leaves side by side in a `Series` of the trees, in tree order."""
    out: Runs = []
    for part in series:
        if isinstance(part, str):
            continue
        run: list[str] = []
        for p in (*part.parts, None):
            if isinstance(p, str) and isinstance(part, Series):
                run.append(p)
                continue
            out.extend([tuple(run)] if len(run) > 1 else [])
            run = []
            out.extend(series_runs((p,)) if p is not None else [])
    return out


def _facing_path(comp: Sequence[str], hops: Hops, runs: Runs, faces: AbstractSet[tuple[str, str]]) -> list[str]:
    """The path from its natural first end, else from its other end when only that walk faces (R4824, R4825).

    Which end a path starts from is a fact of the pins' sides, so no order is decided here.
    """
    first = _path(comp, hops, runs)
    other = _path(comp, hops, runs, first[-1])
    return first if _all_face(first, faces) or not _all_face(other, faces) else other


def _all_face(path: Sequence[str], faces: AbstractSet[tuple[str, str]]) -> bool:
    return all(hop in faces for hop in pairwise(path))


def _path(comp: Sequence[str], hops: Hops, runs: Runs, start: str | None = None) -> list[str]:
    """The boxes in the order of the series run that joins them hop by hop, else from `start` (the first end).

    Only called on a component that is a path.
    """
    for run in runs:
        for i in range(len(run) - len(comp) + 1):
            window = run[i : i + len(comp)]
            if set(window) == set(comp) and all(_pair(a, b) in hops for a, b in pairwise(window)):
                return [window[-k] for k in range(1, len(window) + 1)] if start == window[-1] else list(window)
    near = _neighbours(comp, hops)
    start = start or min((b for b in comp if len(near[b]) == 1), key=natural_key)
    out, prev = [start], ""
    while len(out) < len(comp):
        out.append(next(b for b in near[out[-1]] if b != prev))
        prev = out[-2]
    return out


def _refused(comp: Sequence[str], hops: Hops, given: tuple[Ends, Runs], faces: AbstractSet[tuple[str, str]]) -> bool:
    """True when the component is no chain of boxes: three or more neighbours, a ring, a stray net or pins that do not face."""
    ends, runs = given
    if not _is_path(_neighbours(comp, hops)):
        return True
    return _other_reason(comp, hops, ends) or not _all_face(_facing_path(comp, hops, runs, faces), faces)


def _other_reason(comp: Sequence[str], hops: Hops, ends: Ends) -> bool:
    """True when a box of the component is no column cell: it is wired by a net that is no hop."""
    return _other_net(comp, {n for a, b in hops if a in comp for n in hops[a, b]}, ends) is not None


def _other_net(comp: Sequence[str], own: AbstractSet[str], ends: Ends) -> str | None:
    """The first net that touches a box of the component and is neither a hop nor an attachment."""
    for net in sorted(ends, key=natural_key):
        touches = any(e.pin.sym in comp for e in ends[net])
        if touches and net not in own and attached_pin(ends[net]) is None:
            return net
    return None


def _facing(hop: tuple[str, str], hops: Hops, ends: Ends, drawn: Mapping[str, Sym], edges: Edges) -> bool:
    """True when the hop nets leave a by foot-edge pins and reach b by head-edge pins."""
    (a, b), (head, foot) = hop, edges
    key = _pair(a, b)
    side = {(s.id, p.id): p.side for s in (drawn[a], drawn[b]) for p in s.pins}
    pins = [e.pin for net in hops[key] for e in ends[net]]
    return all(side[p.sym, p.pin] == (foot if p.sym == a else head) for p in pins)


def _chain(path: Sequence[str], hops: Hops, ends: Ends, drawn: Mapping[str, Sym]) -> BoxChain:
    """The path with each hop's nets from the pin nearest the box's left edge, then by key.

    The first net of a hop is the one the lane anchors both boxes on, so equal pin offsets on
    both boxes of a hop run straight down.
    """
    out = []
    for a, b in pairwise(path):
        nets = hops[_pair(a, b)]
        out.append(tuple(sorted(nets, key=lambda n: (next(p.dx for p in drawn[a].pins if p.id == pin_on(n, a, ends)), natural_key(n)))))
    return BoxChain(tuple(path), tuple(out))


def _hop_facts(comp: Sequence[str], hops: Hops, ends: Ends, drawn: Mapping[str, Sym], edges: Edges) -> HopFacts:
    """Each hop of the component both ways up: its nets in lane order, and whether it faces."""
    nets: dict[tuple[str, str], tuple[str, ...]] = {}
    for a, b in (k for k in hops if k[0] in comp):
        for up, down in ((a, b), (b, a)):
            nets[up, down] = _chain((up, down), hops, ends, drawn).hops[0]
    faces = {p for p in nets if _facing(p, hops, ends, drawn, edges)}
    return HopFacts(nets, faces)


def _without_hops(ends: Ends, boxes: AbstractSet[str], gone: AbstractSet[str]) -> Ends:
    """The nets a column draws leave the ends; a column box's other end is marked "chain"."""
    return {net: tuple(NetEnd(e.net, e.elem, e.pin, "chain") if e.pin.sym in boxes else e for e in es) for net, es in ends.items() if net not in gone}
