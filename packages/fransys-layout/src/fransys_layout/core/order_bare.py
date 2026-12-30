"""Stage 3, seating: a block with no host of its own stands beside its circuit (layout-0288).

A box wired by trunks alone is a card block with `columns=()` (layout-0283). It takes the place
right after the fan block that most trunk ends at the box reach, the lower block rank breaking a
tie (R6163). With no such block and no peer card it stands at the unit's end, as does
a box of a chain that stage 1 refused (0289, R348) and that is too short to walk (R7465). Stage 4
cuts only seated cards.

A column block of row-group members alone (strip terminals), on no box pin and in no fan, stands
after the one card or fan block that shares a host key with it (R5143, R5176). The caller names the
keys in order; a key that none or several hosts share passes to the next, and with none left the
block keeps its place.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import replace
from types import MappingProxyType
from typing import TYPE_CHECKING, Literal, NamedTuple

from fransys_model.kernel import NaturalKey, natural_key

from .blocks_hints import block_names
from .topology_boxchain import chain_before

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from .flow_values import Block, BlockList, Column, FlowGraph
    from .sym_values import Sym

_NO_PIN = natural_key("")

HostKey = Literal["row_group", "net"]


def is_bare(block: Block) -> bool:
    """The one place that asks whether a block is a card with no column."""
    return block.holds_box and not block.columns


class Seating(NamedTuple):
    ranks: Mapping[str, int]
    held: frozenset[str] = frozenset()
    exits: Mapping[tuple[str, str], int] = MappingProxyType({})
    sheet: Mapping[str | None, int] = MappingProxyType({})  # a group's sheet call


def seat_bare_cards(unit: BlockList, flow: FlowGraph, symbols: Sequence[Sym], host_keys: Sequence[HostKey], seating: Seating) -> BlockList:
    """The unit with each column-less card and lone column block moved to its place.

    A card stands beside its fan block, after its peer, or at the end; tag order holds only for cards with no peer.
    """
    bare = [b for b in unit.blocks if is_bare(b)]
    lone = _lone_hosts(unit, flow, symbols, host_keys)
    if not bare and not lone:
        return unit
    rest = [b for b in unit.blocks if not is_bare(b) and b.id not in lone]
    fan, peer, kept = _hosts(bare, rest, unit, flow, seating._replace(exits=_exits(flow, symbols)))
    pin = {c.id: _pin_key(c, peer[c.id], flow) for c in bare if c.id in peer}
    ordered = sorted(bare, key=lambda b: (pin.get(b.id, _NO_PIN), seating.ranks[b.id]))
    columns = [(b, lone[b.id]) for b in unit.blocks if b.id in lone]
    moved = [*(replace(c, seat="beside") for c in ordered), *(b for b, _ in columns)]
    near, cols = {**fan, **peer, **{b.id: h for b, h in columns}}, {c.id: c for c in flow.columns}
    held = frozenset(b.id for b in moved if block_names(b, cols) & seating.held or b.anchor in kept)
    hosts = {b.id: near[b.id] for b in moved if b.id in near and (b.id not in held or near[b.id].group == b.group)}
    return replace(unit, blocks=_stand(unit.blocks, moved, hosts, held))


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


def _hosts(
    bare: Sequence[Block], rest: Sequence[Block], unit: BlockList, flow: FlowGraph, seating: Seating
) -> tuple[dict[str, Block], dict[str, Block], set[str]]:
    """Each card's fan block, else the card block of its peer; the set is the boxes of the chains an asked order keeps in place."""
    peers, by_anchor = _peers(flow), {b.anchor: b for b in unit.blocks if b.holds_box}
    fan = {c.id: h for c in bare if (h := _host(c, rest, flow, seating)) is not None}
    loose = {c.anchor for c in bare if c.id not in fan}
    links = {a: near & loose for a, near in peers.items() if a in loose}
    asked = {c.anchor for c in bare if block_names(c, {}) & seating.held}
    walked, kept = chain_before(links, seating.exits, asked)
    before = {a: by_anchor[b] for a, b in walked.items()}
    peer = {c.id: h for c in bare if c.id not in fan and (h := _peer_host(c, peers, by_anchor) or before.get(c.anchor or "")) is not None}
    return fan, peer, kept


def _stand(blocks: Sequence[Block], moved: Sequence[Block], hosts: Mapping[str, Block], held: frozenset[str]) -> tuple[Block, ...]:
    """Each moved block after its host, else at the end; a held one with no host keeps its place."""
    after: dict[str, list[Block]] = {}
    end: list[Block] = []
    for b in moved:
        if b.id in hosts:
            after.setdefault(hosts[b.id].id, []).append(b)
        elif b.id not in held:
            end.append(b)
    seated, gone = {b.id: b for b in moved}, hosts.keys() | {b.id for b in end}
    out: list[Block] = []
    for b in (*(seated.get(x.id, x) for x in blocks if x.id not in gone), *end):
        out += _with_cards(b, after)
    return tuple(out)


def _with_cards(block: Block, after: Mapping[str, Sequence[Block]]) -> list[Block]:
    """The block and the cards seated after it, each with the cards seated after that."""
    return [block, *(y for c in after.get(block.id, ()) for y in _with_cards(c, after))]


def _peers(flow: FlowGraph) -> dict[str, frozenset[str]]:
    """Each box to the other boxes its nets meet at box pins."""
    out: dict[str, set[str]] = {}
    for fan in flow.fans:
        boxes = {a.pin.sym for a in fan.attached if a.column is None}
        for box in boxes:
            out.setdefault(box, set()).update(boxes - {box})
    return {box: frozenset(near) for box, near in out.items()}


def _exits(flow: FlowGraph, symbols: Sequence[Sym]) -> dict[tuple[str, str], int]:
    """Each box and peer to where along the box its leftmost pin to that peer stands."""
    dx = {(s.id, p.id): p.dx for s in symbols for p in s.pins}
    out: dict[tuple[str, str], int] = {}
    for fan in flow.fans:
        pins = [a.pin for a in fan.attached if a.column is None]
        for a, b in ((a, b) for a in pins for b in pins if a.sym != b.sym):
            out[a.sym, b.sym] = min(dx[a.sym, a.pin], out.get((a.sym, b.sym), dx[a.sym, a.pin]))
    return out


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
    fans = [f.attached for f in flow.fans]
    keys = [natural_key(a.pin.pin) for att in fans if any(x.pin.sym == card.anchor for x in att) for a in att if a.pin.sym == host.anchor]
    return min(keys, default=_NO_PIN)


def _host(card: Block, blocks: Sequence[Block], flow: FlowGraph, seating: Seating) -> Block | None:
    """The fan block most trunk ends at the card's box reach; None when none has one, or they stand on two sheet calls (SHEET-HINT)."""
    ends: Counter[str] = Counter()
    for fan in flow.fans:
        attached = fan.attached
        n = sum(1 for a in attached if a.column is None and a.pin.sym == card.anchor)
        cols = {a.column for a in attached if a.column}
        for b in blocks:
            if n and b.fan is not None and cols & set(b.columns):
                ends[b.id] += n
    if not ends or len({seating.sheet.get(b.group) for b in blocks if b.id in ends}) > 1:
        return None
    best = min(ends, key=lambda i: (-ends[i], seating.ranks[i]))
    return next(b for b in blocks if b.id == best)
