"""Stage 2 members: the columns of a card, a fan or a column block, and their group (layout-0279).

A block's id is made once from its kind and anchor or first column and is never read back; a
`Member` carries the box and the fan it stands on, so nothing here parses an id.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from fransys_model.kernel import UnionFind

from .band import trunk_room
from .blocks_card import box_pin, pin_order
from .cut_height import lowered
from .flow_values import Block, block_id
from .order import id_ranks

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from .blocks_card import CardEdges
    from .flow_values import BlockKind, Column, Fan, FlowGraph
    from .sym_values import Sym
    from .values import Options, PlacementProblem


@dataclass(frozen=True, slots=True)
class Env:
    """The lookups every stage 2 helper reads, built once per call."""

    flow: FlowGraph
    problem: PlacementProblem
    options: Options
    syms: Mapping[str, Sym]
    columns: Mapping[str, Column]
    fans: Mapping[str, Fan]
    col_group: Mapping[str, str | None]
    rank: Mapping[str, int]  # a group's rank
    ranks: Mapping[str, int]  # a symbol's, column's or fan's rank (id_ranks)
    sheet: Mapping[str | None, int]  # a group's sheet call (SHEET-HINT); no entry for a group none names


@dataclass(frozen=True, slots=True)
class Member:
    """What one block stands on: a box, a fan or neither, and its columns in block order."""

    kind: BlockKind
    anchor: str | None
    fan: str | None
    cols: tuple[str, ...]


@dataclass(slots=True)
class _Acc:
    boxes: list[str] = field(default_factory=list)
    fans: list[str] = field(default_factory=list)
    cols: list[str] = field(default_factory=list)


def make_env(flow: FlowGraph, problem: PlacementProblem, options: Options) -> Env:
    syms = {s.id: s for s in problem.symbols}
    rank = {g: i for i, g in enumerate(problem.hints.group_order)}
    fans = {f.id: f for f in flow.fans}
    groups = {c.id: column_group(c, syms, rank) for c in flow.columns}
    return Env(flow, problem, options, syms, {c.id: c for c in flow.columns}, fans, groups, rank, id_ranks(flow, problem), problem.hints.sheet_call)


def column_group(column: Column, syms: Mapping[str, Sym], rank: Mapping[str, int]) -> str | None:
    """The most frequent group of the column's symbols; a tie goes to the foot symbol's group, then the earlier in authored order."""
    cells = (syms[c.sym].group for lane in column.lanes for c in lane.cells)
    votes = Counter(g for g in cells if g)
    if not votes:
        return None
    best = max(votes.values())
    foot = syms[column.lanes[0].cells[-1].sym].group
    if votes.get(foot) == best:
        return foot
    return min((g for g, n in votes.items() if n == best), key=lambda g: rank.get(g, len(rank)))


def attached_boxes(flow: FlowGraph) -> dict[str, str]:
    """Column to the box whose pin its head or foot meets, the first found."""
    return {c.id: c.box_pins[0].pin.sym for c in flow.columns if c.box_pins}


def _fan_node(fan: Fan, col: str, env: Env) -> str:
    """The fan as `col`'s sheet call sees it: columns of two calls never join through it (SHEET-HINT)."""
    return f"fan:{fan.id}:{env.sheet.get(env.col_group[col])}"


def _unite(box_of: Mapping[str, str], spill: Sequence[str], live: Sequence[tuple[Fan, list[str]]], env: Env) -> UnionFind[str]:
    uf: UnionFind[str] = UnionFind()
    for col, box in box_of.items():
        if col not in spill:
            uf.union(f"box:{box}", f"col:{col}")
    for fan, free in live:
        for col in free:
            uf.union(_fan_node(fan, col, env), f"col:{col}")
    return uf


def members(env: Env, box_of: Mapping[str, str], spill: Sequence[str]) -> list[Member]:
    """Union attached columns with their box, and a fan's free columns with the fan, one sheet call at a time.

    A spilled column joins no box and, being in box_of, no fan: it stands alone.
    """
    live = [(f, list(dict.fromkeys(a.column for a in f.attached if a.column and a.column not in box_of))) for f in env.flow.fans]
    uf = _unite(box_of, spill, live, env)
    acc: dict[str, _Acc] = {}
    for box in sorted(set(box_of.values()), key=lambda b: env.ranks[b]):
        acc.setdefault(uf.find(f"box:{box}"), _Acc()).boxes.append(box)
    for fan, free in live:
        for node in dict.fromkeys(_fan_node(fan, col, env) for col in free):
            acc.setdefault(uf.find(node), _Acc()).fans.append(fan.id)
    for c in env.flow.columns:
        acc.setdefault(uf.find(f"col:{c.id}"), _Acc()).cols.append(c.id)
    return [*(_member(a, env) for a in acc.values()), *_free_boxes(env, box_of)]


def chain_boxes(flow: FlowGraph) -> set[str]:
    """The boxes in any lane of a chain column: the column's block holds them (layout-0289)."""
    return {c.sym for col in flow.columns if col.is_chain for ln in col.lanes for c in ln.cells}


def _free_boxes(env: Env, box_of: Mapping[str, str]) -> list[Member]:
    """A card with no columns for each drawn box no column meets: the empty case of a card.

    A box that is a cell of a chain column is held by that column's block (layout-0289).
    """
    held = set(box_of.values()) | chain_boxes(env.flow)
    free = (s for s in env.flow.drawn if env.syms[s].box is not None and s not in held)
    return [Member("box", s, None, ()) for s in sorted(free, key=lambda s: env.ranks[s])]


def _member(acc: _Acc, env: Env) -> Member:
    """A member's box, fan and columns, each first by rank."""
    ranked = sorted(acc.cols, key=lambda c: env.ranks[c])
    if acc.boxes:
        box = min(acc.boxes, key=lambda b: env.ranks[b])
        spec = env.syms[box].box
        return Member("box", box, None, tuple(pin_order(ranked, env.columns, spec.order) if spec else ranked))
    if acc.fans:
        return Member("fan", None, min(acc.fans, key=lambda f: env.ranks[f]), tuple(ranked))
    return Member("column", None, None, tuple(ranked))


def block_group(m: Member, env: Env) -> str | None:
    """A card takes its box's group; a fan its box-pin driver's of the same sheet call, else the majority of its legs (L2); a column its own."""
    if m.anchor is not None:
        return env.syms[m.anchor].group
    fan = env.fans.get(m.fan or "")
    if fan is not None:
        driver = next((env.syms[d.pin.sym].group for d in fan.drivers if d.column is None), None)
        if driver and env.sheet.get(driver) == env.sheet.get(env.col_group[m.cols[0]]):
            return driver
        legs = (env.col_group.get(a.column or "") for a in fan.legs if a.column in m.cols)
        votes = Counter(g for g in legs if g)
        if votes:
            best = max(votes.values())
            return min(
                (g for g, n in votes.items() if n == best),
                key=lambda g: (env.rank.get(g, len(env.rank)), min(env.ranks[c] for c in m.cols if env.col_group[c] == g)),
            )
    return env.col_group.get(m.cols[0]) if m.cols else None


def draft_block(m: Member, edges: CardEdges | None, env: Env) -> Block:
    """The block of a member with its estimate left at 0; blocks.py measures them."""
    fan = env.fans.get(m.fan or "")
    keep_whole = m.anchor is not None or (fan is not None and fan.bundled) or any(len(env.columns[c].lanes) > 1 for c in m.cols)
    return Block(
        block_id(m.kind, m.anchor or m.cols[0]),
        m.kind,
        m.cols,
        m.anchor,
        m.fan,
        block_group(m, env),
        0,
        keep_whole=keep_whole,
        forced_break_before=False,
        seat="none",
        pin_edges=edges.pin_edges if edges else (),
    )


def height_est(block: Block, env: Env) -> int:
    """A card: the box body plus, per edge, its tallest column and a wire; else the tallest column.

    A fan adds two trunk lanes' worth of grid.
    """
    o = env.options
    if block.anchor is not None:
        edge_of = dict(block.pin_edges)
        tall: dict[str, int] = {}
        for c in block.columns:
            edge = edge_of.get(box_pin(env.columns[c]) or "", o.card_edges[1])
            tall[edge] = max(tall.get(edge, 0), lowered(env.columns[c].height, [env.columns[c]], o))
        return env.syms[block.anchor].body.h + sum(h + o.wire_min for h in tall.values())
    fan = env.fans.get(block.fan or "")
    tallest = max(lowered(env.columns[c].height, [env.columns[c]], o) for c in block.columns)
    return tallest + (sum(trunk_room(fan.lanes, o.wiring_grid, pitch=o.wiring_grid)) if fan else 0)
