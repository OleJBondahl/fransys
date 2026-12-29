"""Stage 2, blocks: cards, fans and columns in group order (layout-0279).

A card is a box with the columns on its pins, a fan the free columns of one trunk, a column
stands alone. Two edges (E4) split a box's pins by halves; the columns a half cannot hold leave
the card as free blocks (CARD_OVERFULL). A fan or column block's width is `cut_measured.block_widths`.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import replace
from typing import TYPE_CHECKING

from fransys_model.kernel import natural_key

from .arrow_reserve import reserve_x
from .blocks_card import CardEdges, card_edges, overfull
from .blocks_check import box_findings
from .blocks_hints import apply_hints, spilled_first
from .blocks_members import (
    Env,
    attached_boxes,
    chain_boxes,
    draft_block,
    height_est,
    make_env,
    members,
)
from .flow_values import BlockList
from .values import Size

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from collections.abc import Set as AbstractSet

    from .arrow_reserve import RowReserve
    from .flow_values import Block, FlowGraph
    from .values import Finding, Options, PlacementProblem


def _less(problem: PlacementProblem, arrows: int) -> PlacementProblem:
    """The problem on a page narrowed by the arrows a card's row keeps free (RL-W2)."""
    return replace(problem, area=Size(problem.area.w - arrows, problem.area.h))


def assign_blocks(
    flow: FlowGraph,
    problem: PlacementProblem,
    options: Options,
    arrows: Mapping[str | tuple[str, str], RowReserve] | None = None,
) -> BlockList:
    """The problem's blocks in group order; a problem is one drawing set, one unit (R6173).

    `arrows` is the measured arrow width of each card's row, which its edges must leave free.
    """
    env = make_env(flow, problem, options)
    box_of = attached_boxes(flow)
    by_box: dict[str, list[str]] = defaultdict(list)
    for col, box in box_of.items():
        by_box[box].append(col)
    edges = {
        b: card_edges(b, cols, flow, _less(problem, reserve_x(arrows or {}, b)), options)
        for b, cols in sorted(by_box.items(), key=lambda kv: natural_key(kv[0]))
    }
    spill = [c for e in edges.values() for c in e.spilled]
    blocks = [_sized(draft_block(m, edges.get(m.anchor or ""), env), env) for m in members(env, box_of, spill)]
    return _unit_list(blocks, _notes(edges, by_box, blocks, env), env, {c: box_of[c] for c in spill})


def _sized(block: Block, env: Env) -> Block:
    """The block with its height_est."""
    return replace(block, height_est=height_est(block, env))


def _notes(
    edges: Mapping[str, CardEdges],
    by_box: Mapping[str, Sequence[str]],
    blocks: Sequence[Block],
    env: Env,
) -> tuple[Finding, ...]:
    """The overfull cards, then the drawn boxes held by other than one block."""
    overfull_cards = (overfull(box, e.spilled, len(by_box[box])) for box, e in edges.items() if e.spilled)
    cells = chain_boxes(env.flow)
    return (*overfull_cards, *box_findings([d for d in env.flow.drawn if d not in cells], env.syms, blocks))


def _unit_list(blocks: Sequence[Block], notes: Sequence[Finding], env: Env, spilled: Mapping[str, str]) -> BlockList:
    """Group order, then the rank of the block's lead symbol (layout-0388), natural key only between equal ranks, then hints.

    Each spilled column stands right after its card (PAGE-CUT); `spilled` maps the column to its box.
    """
    rank = env.rank
    ordered = sorted(blocks, key=lambda b: (rank.get(b.group or "", len(rank)), *env.stands[_lead(b, env)]))
    broken = {c.id for c in env.columns.values() if any(e.pin in env.problem.stranded for e in c.box_pins)}
    out = _beside_card(apply_hints(ordered, env.problem.hints, env), spilled, broken)
    return BlockList(tuple(out), tuple(notes))


def _lead(block: Block, env: Env) -> str:
    """The symbol a block stands by: its box, else the first symbol of its first column."""
    return block.anchor or env.columns[block.columns[0]].lanes[0].cells[0].sym


def _beside_card(blocks: Sequence[Block], spilled: Mapping[str, str], broken: AbstractSet[str]) -> list[Block]:
    """Each block of a spilled column moved right behind the card block of its box; from the first `broken` one on a new page."""
    gone = [b for b in blocks if set(b.columns) & spilled.keys()]
    kept = [b for b in blocks if b not in gone]
    out: list[Block] = []
    for card in kept:
        mine = [g for g in gone if spilled[g.columns[0]] == card.anchor]
        at = next((i for i, g in enumerate(mine) if set(g.columns) & broken), len(mine))
        out += [card, *mine[:at], *spilled_first(mine[at:])]
    return out
