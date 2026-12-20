"""The cut's piece fact: which pins of a required group one drawn piece holds, read once as connectivity (layout-0508 A21).

A piece is joined to its group by ink, one page's trunk or routed link, a planned arrow or tag pair, or a join wire.
A piece left apart is joined by a reference the loop stands, or ended by a stub.
"""

from __future__ import annotations

from itertools import pairwise, permutations
from typing import TYPE_CHECKING

from fransys_model.kernel import UnionFind

from .errors import CoreError
from .flow_values import lane_pair, one_net
from .values import PinRef, RefKind

if TYPE_CHECKING:
    from collections.abc import Collection, Hashable, Iterable, Mapping, Sequence

    from .flow_values import Attach, Cell, Fan, FlowGraph
    from .sym_values import Sym
    from .values import Ref

__all__ = ("fan_pins", "hole_pin", "join", "joined", "key", "pairs", "split", "through", "tied", "trunked")

type Pair = tuple[PinRef, PinRef]
_PAIR = 2


def tied(symbols: Iterable[Sym]) -> list[tuple[PinRef, ...]]:
    """The pins each symbol ties into one node (its ports tied through its body), the one home of the node list."""
    return [tuple(PinRef(s.id, p) for p in node) for s in symbols for node in s.nodes if len(node) > 1]


def fan_pins(fans: Iterable[Fan], nodes: Iterable[Sequence[PinRef]]) -> dict[PinRef, set[PinRef]]:
    """The pins of the fan each fan pin stands on: a pin of the fan, or one tied to it in a node (`tied`)."""
    mates = {p: n for n in nodes for p in n}
    return {a.pin: {m for b in (*f.drivers, *f.legs) for m in (b.pin, *mates.get(b.pin, ()))} for f in fans for a in (*f.drivers, *f.legs)}


def key(pin: PinRef) -> str:
    """The union-find key of a pin."""
    return f"{pin.sym}\x00{pin.pin}"


def joined(pairs_: Iterable[Pair]) -> UnionFind[str]:
    """The pins one drawn piece holds, transitively, over `pairs_`."""
    uf: UnionFind[str] = UnionFind()
    for a, b in pairs_:
        uf.union(key(a), key(b))
    return uf


def _components(group: Sequence[PinRef], where: Mapping[str, Hashable], piece: UnionFind[str], *, linked: bool) -> list[list[PinRef]]:
    """The placed pins of `group` in one drawn piece; a model link group also joins its pins by a row of a page (CL1, R676).

    A symbol's body joins nothing: each side of a terminal is its own conductor.
    """
    parts: list[list[PinRef]] = []
    for pin in (p for p in group if p.sym in where):
        mine = [pin]
        for part in [q for q in parts if any((linked and where[b.sym] == where[pin.sym]) or piece.find(key(pin)) == piece.find(key(b)) for b in q)]:
            mine += part
            parts.remove(part)
        parts.append(mine)
    return parts


def pairs(refs: Sequence[Ref], net_of: Mapping[PinRef, str]) -> set[Pair]:
    """The pairs a planned arrow or tag joins: its ends, two by two, and each lane an end stands for (`also`) to its own net's pin at the other end.

    A stub or copy joins nothing (CL1, R1133).
    """
    out: set[Pair] = set()
    for r in refs:
        if r.kind in {RefKind.TAG, RefKind.ARROW}:
            out.update(permutations([e.pin for e in r.ends if e.pin], 2))
            out.update((p, q) for a, b in permutations(r.ends, 2) for p in a.also for q in b.also if one_net((p, q), net_of))
    return out


def _sides(attached: Iterable[Attach], where: Mapping[str, int]) -> list[list[PinRef]]:
    """The pins of `attached` per page: the ones a single wire of that page ties."""
    by_page: dict[int, list[PinRef]] = {}
    for a in attached:
        if (page := where.get(a.column or a.pin.sym)) is not None:
            by_page.setdefault(page, []).append(a.pin)
    return list(by_page.values())


def _ties(fan: Fan) -> tuple[str | None, ...]:
    """The nets one trunk wire ties: each lane of a bundle is its own net's wire; a plain fan's one wire ties all (CL1)."""
    return fan.nets if fan.lanes > 1 else (None,)


def trunked(flow: FlowGraph, where: Mapping[str, int], net_of: Mapping[PinRef, str]) -> set[Pair]:
    """The pairs one page's wire joins besides the ink: a fan's attachments share its trunk, a routed link's ends its wire, a lane its cells.

    A column's lane passes its net from cell to cell: through a cell whose two pins are on one net, and by the lane wire between
    consecutive cells (route_wires `_lane`).
    """
    sides = [s for fan in flow.fans for net in _ties(fan) for s in _sides([a for a in (*fan.drivers, *fan.legs) if net in (None, a.net)], where)]
    sides += [s for col in flow.columns if col.id in where for lane in col.lanes for s in _laned(lane.cells, net_of)]
    return {pair for side in sides for pair in permutations(side, 2)}


def through(cells: Sequence[Cell], net_of: Mapping[PinRef, str]) -> list[Pair]:
    """The pin pairs a cell's top and bottom pins make on one net: the page's wire passes through the cell."""
    return [pair for c in cells if c.top_pin and c.bottom_pin and one_net(pair := (PinRef(c.sym, c.top_pin), PinRef(c.sym, c.bottom_pin)), net_of)]


def _laned(cells: Sequence[Cell], net_of: Mapping[PinRef, str]) -> list[list[PinRef]]:
    """The pin pairs a lane joins on its page: through a cell, and the lane wire between two consecutive cells."""
    between = [pair for a, b in pairwise(cells) if not isinstance(pair := lane_pair(a, b, net_of), str)]
    return [list(pair) for pair in (*through(cells, net_of), *between)]


def split(group: Sequence[PinRef], where: Mapping[str, Hashable], piece: UnionFind[str], conductors: Collection[Pair]) -> list[list[PinRef]]:
    """The pieces of a required group not drawn whole, [] when whole."""
    linked = not (len(group) == _PAIR and (tuple(group) in conductors or (group[1], group[0]) in conductors))
    parts = _components(group, where, piece, linked=linked)
    return parts if len(parts) > 1 or len(group) > sum(map(len, parts)) else []


def hole_pin(part: Sequence[PinRef], far_ends: Collection[Pair], net_of: Mapping[PinRef, str]) -> PinRef:
    """The pin a drawn piece is marked at: its first pin in far-end order wired to a pin outside it (R676), else its first pin with a net.

    The far ends come in `stub_far_order`, so the pin does not follow the order of the group's pins (R1717).
    """
    held = [a for a, _ in far_ends if a in part and a in net_of]
    outside = [a for a, b in far_ends if a in part and a in net_of and b not in part]
    if (pin := next(iter(outside), None) or next(iter(held), None) or next((p for p in part if p in net_of), None)) is None:
        msg = f"cut: a pin of a required group has no ink and no reference: {part[0].sym} {part[0].pin}"
        raise CoreError(msg)
    return pin


def join(part: Sequence[PinRef], rest: Sequence[PinRef], far_ends: Collection[Pair], net_of: Mapping[PinRef, str]) -> tuple[str, Pair]:
    """The pair the loop tags to join `part` to `rest`: its first undrawn conductor into `rest`, else its marked pin and the rest's."""
    pair = next(((a, b) for a, b in far_ends if a in part and b in rest), (hole_pin(part, far_ends, net_of), hole_pin(rest, far_ends, net_of)))
    return net_of[pair[0]], pair
