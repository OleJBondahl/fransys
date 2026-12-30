"""Stage 1, y cycle split: the y graph of a flow, the nets to cross-link, the fans left over.

Stage 5 holds each lane's cells in order and each fan's drivers above its legs. A cell standing
twice in one column (a symbol dealt into two lanes, a folded member's join) is one node. A ring
through those is unsolvable, so the nets that close it leave their fans and become cross links.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import replace
from itertools import combinations, permutations
from typing import TYPE_CHECKING

from fransys_model.kernel import UnionFind

from .errors import CoreError
from .flow_values import Attach, CrossLink, Fan
from .topology_cycles import cyclic_parts, y_cycle_cuts

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from collections.abc import Set as AbstractSet

    from .flow_values import Column
    from .topology_cycles import Edge
    from .values import PinRef

type NetOf = Mapping[PinRef, str]
type Nodes = dict[tuple[str, int, int], str]
type Boxes = dict[str, str]
type Joined = tuple[AbstractSet[tuple[PinRef, PinRef]], AbstractSet[tuple[PinRef, PinRef]]]  # the conductors, the lane wires


def _box_end(col: Column) -> tuple[str, str] | None:
    """The box and the node of the cell a column's first box-pin end stands on (stage 5 attach)."""
    first = next((b for b in col.box_pins if not b.trunk), None)
    if first is None:
        return None
    return first.pin.sym, f"{col.id}:{first.lane}:{len(col.lanes[first.lane].cells) - 1 if first.foot else 0}"


def _column_nodes(col: Column, uf: UnionFind[str]) -> Nodes:
    """Name the cells of one column; a symbol in two lanes and a head join are one node."""
    first: dict[str, str] = {}
    ids: Nodes = {}
    for li, lane in enumerate(col.lanes):
        for i, cell in enumerate(lane.cells):
            ids[col.id, li, i] = node = f"{col.id}:{li}:{i}"
            uf.find(node)
            if cell.sym in first:
                uf.union(first[cell.sym], node)
            first.setdefault(cell.sym, node)
    for li, end in enumerate(col.heads):
        if end.is_join and end.pin is not None:
            uf.union(first[end.pin.sym], f"{col.id}:{li}:0")
    return ids


def _nodes(columns: Sequence[Column]) -> tuple[Nodes, Boxes]:
    """The y node of every cell and every box: a symbol in two lanes, a join, or a box is one."""
    uf, ids = UnionFind(), {}
    for col in columns:
        ids.update(_column_nodes(col, uf))
    boxes: Boxes = {}
    for col in columns:
        if (at := _box_end(col)) is not None:
            uf.union(f"box:{at[0]}", at[1])
            boxes[at[0]] = f"box:{at[0]}"
    return {k: uf.find(n) for k, n in ids.items()}, {b: uf.find(n) for b, n in boxes.items()}


def _end_node(a: Attach, nodes: tuple[Nodes, Boxes]) -> str:
    """The y node an attachment stands on: its cell, or its box."""
    cells, boxes = nodes
    if a.column is not None:
        return cells[a.column, a.lane, a.cell]
    return boxes.get(a.pin.sym, f"box:{a.pin.sym}")


def _owner(fan: Fan, a: Attach) -> str:
    """What a cut takes out for one attachment: its net, or its whole bundle."""
    return fan.id if fan.bundled else a.net


def _fan_edges(fan: Fan, nodes: tuple[Nodes, Boxes], net_of: NetOf | None) -> set[Edge]:
    """Each driver above each leg; a box pin stands on its box's node; gone once a net is cut."""
    ends = [[(_end_node(a, nodes), None if net_of is None else _owner(fan, a)) for a in side] for side in (fan.drivers, fan.legs)]
    return {(a, b, frozenset(o for o in (oa, ob) if o is not None)) for a, oa in ends[0] for b, ob in ends[1]}


def y_edges(columns: Sequence[Column], fans: Sequence[Fan], net_of: NetOf | None) -> list[Edge]:
    """Stack edges (fixed, head above foot) and fan edges (owned by their net or bundle)."""
    nodes = _nodes(columns)
    cells = nodes[0]
    out: set[Edge] = set()
    for col in columns:
        for li, lane in enumerate(col.lanes):
            out.update((cells[col.id, li, i - 1], cells[col.id, li, i], frozenset()) for i in range(1, len(lane.cells)))
    for fan in fans:
        out |= _fan_edges(fan, nodes, net_of)
    return sorted(out, key=lambda e: (e[0], e[1], sorted(e[2])))


def y_cycles(columns: Sequence[Column], fans: Sequence[Fan]) -> list[frozenset[str]]:
    """The one test for a y cycle: the cell nodes of every ring; empty when stage 5 can solve."""
    edges = y_edges(columns, fans, None)
    return cyclic_parts([(a, b) for a, b, _ in edges])


def check_acyclic(columns: Sequence[Column], fans: Sequence[Fan]) -> None:
    """Raise when a y cycle is left after the split: the finder missed a ring."""
    rings = y_cycles(columns, fans)
    if rings:
        where = dict.fromkeys(col for (col, _, _), n in _nodes(columns)[0].items() if any(n in ring for ring in rings))
        text = f"stage 1 left a y cycle through columns {', '.join(where)}: the cycle finder missed a ring, report it"
        raise CoreError(text)


def cut_nets(columns: Sequence[Column], fans: Sequence[Fan], net_of: NetOf, ranks: tuple[Mapping[str, int], Mapping[str, int]]) -> frozenset[str]:
    """The nets to take out of their fans: the fewest drivers lost, then the driver symbol that ranks last; a bundle's all together."""
    syms, nets = ranks
    edges = y_edges(columns, fans, net_of)
    cost: dict[str, int] = defaultdict(int)
    keys = {n: (i, 0) for i, n in enumerate(_nodes(columns)[0].values())} | {n: (1, r) for n, r in nets.items()}
    for owner, a in ((_owner(fan, a), a) for fan in fans for a in fan.drivers):
        cost[owner] += 1
        keys[owner] = min(keys.get(owner, (1, 0)), (-syms[a.pin.sym], nets[a.net]))
    bundles = {fan.id: fan.nets for fan in fans if fan.bundled}
    return frozenset(n for o in y_cycle_cuts(edges, cost, keys) for n in bundles.get(o, (o,)))


def _ends_of(fan: Fan, net: str) -> tuple[Attach, ...]:
    """The ends a cut net takes: of two cells a lane wire joins (a hub over its leg), the hub's end only."""
    under = {(a.column, a.lane, a.cell + 1) for a in fan.drivers if a.net == net and a.column is not None}
    return tuple(dict.fromkeys(a for a in fan.attached if a.net == net and (a in fan.drivers or (a.column, a.lane, a.cell) not in under)))


def _split_fan(fan: Fan, cuts: AbstractSet[str]) -> tuple[Fan | None, dict[str, tuple[Attach, ...]]]:
    """The fan without its cut nets (None when a side is empty) and the ends each net takes."""
    rest = tuple(n for n in fan.nets if n not in cuts)
    if len(rest) == len(fan.nets):
        return fan, {}
    drivers = tuple(a for a in fan.drivers if a.net in rest)
    legs = tuple(a for a in fan.legs if a.net in rest)
    if not drivers or not legs:
        return None, {n: _ends_of(fan, n) for n in fan.nets}
    hub = fan.hub if any(a.pin.sym == fan.hub for a in (*drivers, *legs)) else None
    kept = replace(fan, nets=rest, drivers=drivers, legs=legs, hub=hub)
    return kept, {n: _ends_of(fan, n) for n in fan.nets if n in cuts}


def split_fans(
    fans: Sequence[Fan],
    cross: Sequence[CrossLink],
    cuts: AbstractSet[str],
    nets: Mapping[str, int],
) -> tuple[tuple[Fan, ...], tuple[CrossLink, ...]]:
    """Fans without the cut nets, and the cross links with one more per cut net."""
    kept: list[Fan] = []
    links = list(cross)
    for fan in fans:
        one, moved = _split_fan(fan, cuts)
        if one is not None:
            kept.append(one)
        links.extend(CrossLink(net, ends) for net, ends in moved.items())
    return tuple(kept), tuple(sorted(links, key=lambda c: nets[c.net]))


def _leaving(fan: Fan, nodes: tuple[Nodes, Boxes], joined: Joined) -> tuple[list[tuple[Attach, Attach]], set[PinRef], set[PinRef]]:
    """The conductors of a fan's legs on its drivers' nodes, the pins that leave (no conductor or lane wire to one that stays), those legs' pins."""
    conductors, lanes = joined
    above = {_end_node(a, nodes) for a in fan.drivers}
    out = {a.pin for a in fan.legs if _end_node(a, nodes) in above}
    pairs = [(a, b) for a, b in combinations(fan.attached, 2) if (a.pin, b.pin) in conductors or (b.pin, a.pin) in conductors]
    led = [(a, b) for a, b in pairs if not out.isdisjoint((a.pin, b.pin))]
    gone = {a.pin for pair in led for a in pair} - {a.pin for pair in pairs if pair not in led for a in pair}
    while back := {a.pin for a, b in permutations(fan.attached, 2) if a.pin in gone and (a.pin, b.pin) in lanes and b.pin not in gone}:
        gone -= back
    return led, gone, out & gone


def split_conflict_ends(
    columns: Sequence[Column], fans: Sequence[Fan], cross: Sequence[CrossLink], joined: Joined
) -> tuple[tuple[Fan, ...], tuple[CrossLink, ...], tuple[Fan, ...]]:
    """A fan's legs on a node its drivers stand on leave it, one cross link per piece their conductors join (R418, R7523).

    A fan left with no driver or no leg, or a bundle, stays whole for the net cut. That cut
    reads the third value, each fan with only those legs gone: a pin that leaves with a leg still orders the heights.
    """
    nodes, links = _nodes(columns), list(cross)
    kept: list[Fan] = []
    weighed: list[Fan] = []
    for fan in fans:
        led, gone, out = _leaving(fan, nodes, joined)
        drivers, legs = (tuple(a for a in side if a.pin not in gone) for side in (fan.drivers, fan.legs))
        split = led and drivers and legs and not fan.bundled
        kept.append(replace(fan, drivers=drivers, legs=legs) if split else fan)
        weighed.append(replace(fan, legs=tuple(a for a in fan.legs if a.pin not in out)) if split else fan)
        links += [CrossLink(fan.nets[0], ends) for ends in pieces(led)] if split else []
    return tuple(kept), tuple(links), tuple(weighed)


def pieces(pairs: Sequence[tuple[Attach, Attach]]) -> list[tuple[Attach, ...]]:
    """The ends of `pairs`, those a chain of pairs joins together."""
    uf: UnionFind[PinRef] = UnionFind()
    for a, b in pairs:
        uf.union(a.pin, b.pin)
    out: dict[PinRef, list[Attach]] = {}
    for a in dict.fromkeys(a for pair in pairs for a in pair):
        out.setdefault(uf.find(a.pin), []).append(a)
    return [tuple(ends) for ends in out.values()]
