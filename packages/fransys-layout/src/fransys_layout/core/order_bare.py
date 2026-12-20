"""Stage 3, seating: a block with no host of its own stands beside its circuit (layout-0288).

A box wired by trunks alone is a card block with `columns=()` (layout-0283). It takes the place
right after the fan block that most trunk ends at the box reach, the smaller natural key of the
block id breaking a tie. With no such block, and no box-to-box hop, it stands at the unit's end
in a row of its own, as does a box of a chain that stage 1 refused (0289, R348):
a refusal degrades to a drawing. Stage 4 cuts only seated cards.

A column block of row-group members alone (strip terminals), on no box pin and in no fan, stands
after the one card or fan block that shares a host key with it (R5143, R5176). The caller names the
keys in order; a key that none or several hosts share passes to the next, and with none left the
block keeps its place.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import replace
from typing import TYPE_CHECKING, Literal

from fransys_model.kernel import NaturalKey, natural_key

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from .flow_values import Block, BlockList, Column, FlowGraph
    from .sym_values import Sym

_NO_PIN = natural_key("")

HostKey = Literal["row_group", "net"]


def is_bare(block: Block) -> bool:
    """The one place that asks whether a block is a card with no column."""
    return block.holds_box and not block.columns


def is_chain_box(box: str | None, flow: FlowGraph) -> bool:
    """True when a trunk joins the box to nothing but boxes: one hop of a chain."""
    for fan in flow.fans:
        attached = [*fan.drivers, *fan.legs]
        if all(a.column is None for a in attached) and any(a.pin.sym == box for a in attached):
            return True
    return False


def seat_bare_cards(unit: BlockList, flow: FlowGraph, symbols: Sequence[Sym], host_keys: Sequence[HostKey]) -> BlockList:
    """The unit with each column-less card and lone column block moved to its place.

    A card stands beside its fan block, after its peer, or at the end; tag order holds only for cards with no peer.
    """
    bare = [b for b in unit.blocks if is_bare(b)]
    lone = _lone_hosts(unit, flow, symbols, host_keys)
    if not bare and not lone:
        return unit
    rest = [b for b in unit.blocks if not is_bare(b) and b.id not in lone]
    fan, peer = _hosts(bare, rest, unit, flow)
    pin = {c.id: _pin_key(c, peer[c.id], flow) for c in bare if c.id in peer}
    ordered = sorted(bare, key=lambda b: (pin.get(b.id, _NO_PIN), natural_key(b.id)))
    columns = [(b, lone[b.id]) for b in unit.blocks if b.id in lone]
    return replace(unit, blocks=_stand(rest, ordered, columns, {**fan, **peer}, flow))


def _lone_hosts(unit: BlockList, flow: FlowGraph, symbols: Sequence[Sym], host_keys: Sequence[HostKey]) -> dict[str, Block]:
    """Each lone column block to the block it stands beside."""
    cols = {c.id: c for c in flow.columns}
    groups = {s.id: s.row_group for s in symbols if s.row_group is not None}
    lone = [b for b in unit.blocks if b.kind == "column" and _is_lone(b, cols, groups)]
    if not lone:
        return {}
    hosts = [b for b in unit.blocks if b.kind != "column"]
    shared = [{b.id: _groups(b, cols, groups) if key == "row_group" else _nets(b, cols) for b in unit.blocks} for key in host_keys]
    return {b.id: h for b in lone if (h := _only_host(b, hosts, shared)) is not None}


def _is_lone(block: Block, columns: Mapping[str, Column], groups: Mapping[str, str]) -> bool:
    """True when the block meets no box pin and every cell of it is a strip terminal."""
    boxed = any(columns[c].box_pins for c in block.columns)
    return not boxed and all(sym in groups for sym in _syms(block, columns))


def _only_host(block: Block, hosts: Sequence[Block], shared: Sequence[Mapping[str, set[str]]]) -> Block | None:
    """The one host that shares a key with the block, by the first kind of key that exactly one host shares."""
    for keys in shared:
        near = [h for h in hosts if keys[h.id] & keys[block.id]]
        if len(near) == 1:
            return near[0]
    return None


def _syms(block: Block, columns: Mapping[str, Column]) -> list[str]:
    return [x.sym for c in block.columns for lane in columns[c].lanes for x in lane.cells]


def _groups(block: Block, columns: Mapping[str, Column], groups: Mapping[str, str]) -> set[str]:
    return {groups[sym] for sym in _syms(block, columns) if sym in groups}


def _nets(block: Block, columns: Mapping[str, Column]) -> set[str]:
    return {e.net for c in block.columns for e in (*columns[c].heads, *columns[c].feet) if e.net}


def _hosts(bare: Sequence[Block], rest: Sequence[Block], unit: BlockList, flow: FlowGraph) -> tuple[dict[str, Block], dict[str, Block]]:
    """Each card's fan block, else the card block of its peer; a card in neither map goes to the end."""
    peers, by_anchor = _peers(flow), {b.anchor: b for b in unit.blocks if b.holds_box}
    fan = {c.id: h for c in bare if (h := _host(c, rest, flow)) is not None}
    peer = {c.id: h for c in bare if c.id not in fan and (h := _peer_host(c, peers, by_anchor)) is not None}
    return fan, peer


def _stand(
    rest: Sequence[Block], ordered: Sequence[Block], columns: Sequence[tuple[Block, Block]], hosts: Mapping[str, Block], flow: FlowGraph
) -> tuple[Block, ...]:
    """Each block of `rest`, the cards of its fan and its peer leaves after it, then its lone columns; other cards at the end."""
    after: dict[str, list[Block]] = {}
    end: list[Block] = []
    for card in ordered:
        if card.id in hosts:
            after.setdefault(hosts[card.id].id, []).append(replace(card, seat="beside"))
        else:
            end.append(replace(card, seat="beside" if is_chain_box(card.anchor, flow) else "alone"))
    for column, host in columns:
        after.setdefault(host.id, []).append(column)
    out: list[Block] = []
    for b in (*rest, *end):
        out += _with_cards(b, after)
    return tuple(out)


def _with_cards(block: Block, after: Mapping[str, Sequence[Block]]) -> list[Block]:
    """The block and the cards seated after it, each with the cards seated after that."""
    return [block, *(y for c in after.get(block.id, ()) for y in _with_cards(c, after))]


def _peers(flow: FlowGraph) -> dict[str, frozenset[str]]:
    """Each box to the other boxes its nets meet at box pins."""
    out: dict[str, set[str]] = {}
    for fan in flow.fans:
        boxes = {a.pin.sym for a in (*fan.drivers, *fan.legs) if a.column is None}
        for box in boxes:
            out.setdefault(box, set()).update(boxes - {box})
    return {box: frozenset(near) for box, near in out.items()}


def _peer_host(card: Block, peers: Mapping[str, frozenset[str]], by_anchor: Mapping[str | None, Block]) -> Block | None:
    """The one card block a card is wired to by box pins, when it is a hub: a bare peer with one more peer than leaves is a chain link (R2099).

    Of a lone pair the card with the smaller block id hosts.
    """
    near = peers.get(card.anchor or "", frozenset())
    host = by_anchor.get(next(iter(near))) if len(near) == 1 else None
    if host is None or not is_bare(host):
        return host
    around = peers.get(host.anchor or "", frozenset())
    if any(len(peers.get(q, ())) != 1 for q in around):
        return None
    return host if len(around) > 1 or host.id < card.id else None


def _pin_key(card: Block, host: Block, flow: FlowGraph) -> NaturalKey:
    """The first of the host's pins that a net of the card meets, by its id."""
    fans = [(*f.drivers, *f.legs) for f in flow.fans]
    keys = [natural_key(a.pin.pin) for att in fans if any(x.pin.sym == card.anchor for x in att) for a in att if a.pin.sym == host.anchor]
    return min(keys, default=_NO_PIN)


def _host(card: Block, blocks: Sequence[Block], flow: FlowGraph) -> Block | None:
    """The fan block most trunk ends at the card's box reach; None when no fan block has one."""
    ends: Counter[str] = Counter()
    for fan in flow.fans:
        attached = [*fan.drivers, *fan.legs]
        n = sum(1 for a in attached if a.column is None and a.pin.sym == card.anchor)
        cols = {a.column for a in attached if a.column}
        for b in blocks:
            if n and b.fan is not None and cols & set(b.columns):
                ends[b.id] += n
    if not ends:
        return None
    best = min(ends, key=lambda i: (-ends[i], natural_key(i)))
    return next(b for b in blocks if b.id == best)
