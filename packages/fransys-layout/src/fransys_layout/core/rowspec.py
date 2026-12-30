"""Columns measured as one row: the single home of "pack these columns as a row" (layout-0279).

Stage 2 sizes its blocks and stage 4 its cuts with `row_width(one_row(...))`; neither
re-derives a width, so a block stage 2 keeps always fits the row stage 4 plans for it.
"""

from __future__ import annotations

from dataclasses import replace
from itertools import pairwise
from typing import TYPE_CHECKING

from .pack import Faces, attachments, lane_pins, placed_columns
from .pack_row import RowSpec, pin_pitches
from .values import PagePlan, RowPlan

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from .flow_values import Block, FlowGraph
    from .values import Box, Options, PlacementProblem


def _window(
    cols: Sequence[str],
    blocks: Sequence[Block],
    flow: FlowGraph,
    problem: PlacementProblem,
    options: Options,
) -> RowSpec:
    """The row of `cols` in the order given, over `blocks`: placed columns and attach.

    A card block lists the columns hung on it; a column no card lists stands free.
    Its pin_pitch is empty: `one_row` fills it.
    """
    syms = {s.id: s for s in problem.symbols}
    columns = {c.id: c for c in flow.columns}
    by_id = {b.id: b for b in blocks}
    plan = PagePlan(0, (RowPlan(tuple(cols), tuple(by_id)),), groups=())
    here = tuple(columns[c] for c in cols)
    attach = attachments(here, by_id)
    pcs = placed_columns(plan, columns, attach, Faces(by_id, syms, options.card_edges[1], options.flip_turn))
    return RowSpec(tuple(cols), tuple(blocks), pcs, syms, options, attach, {}, more_pins=lane_pins(here, by_id))


def one_row(
    cols: Sequence[str],
    blocks: Sequence[Block],
    flow: FlowGraph,
    on: tuple[PlacementProblem, Options],
    split_boxes: Mapping[tuple[str, str], Box] = frozendict(),
) -> RowSpec:
    """`_window` with each card block's pin pitches read over the block's own columns, so no window changes them.

    The gap after a column holding a strapped symbol (a conductor with both ends on it) holds 2 tracks, so the strap is drawn (R7342).
    `split_boxes` come from a finished cut's splits, so only placement has them: the cut sizes its rows without.
    """
    problem, options = on
    spec = _window(cols, blocks, flow, problem, options)
    pitches: dict[tuple[str, str, str], int] = {}
    for block in blocks:
        if block.holds_box:
            whole = spec if tuple(block.columns) == tuple(cols) else _window(block.columns, [block], flow, problem, options)
            pitches |= pin_pitches(replace(whole, blocks=(block,)), split_boxes)
    held = {a.sym for a, b in problem.facts.far_ends if a.sym == b.sym}
    strapped = {(a, b): 2 for a, b in pairwise(cols) if held & {c.sym for lane in spec.pcs[a].lanes for c in lane}}
    return replace(spec, pin_pitch=pitches, reserves=strapped)


def with_reserves(spec: RowSpec, reserves: Mapping[tuple[str, str], int]) -> RowSpec:
    """`spec` holding the router's `reserves` too, the larger number of tracks per pair."""
    return replace(spec, reserves={**reserves, **{pair: max(n, reserves.get(pair, 1)) for pair, n in spec.reserves.items()}})
