"""Stage 4's left-pack of a unit: where each column stands in one row (layout-0280).

Every number comes from the pack modules: a run of free columns sits `separation` apart, a card
is `row_width` of its own row, and two segments meet at `join_gap`. Items i..j of a unit then
measure `at[j] - at[i] + lead[i] + tail[j]`, the width `row_width` gives the same row.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, NamedTuple

from .hang_build import anchor_folded
from .pack_row import extent, join_gap, reserve_extra, room_lacks, row_width, segments
from .pack_sep import separation
from .rowspec import one_row, with_reserves
from .topology_stand import hung_on_pins

if TYPE_CHECKING:
    from collections.abc import Sequence

    from .cut_measured import Measured
    from .flow_values import Block, BlockList, FlowGraph, Lacks
    from .pack_row import RowSpec
    from .values import Options, PlacementProblem

    _On = tuple[FlowGraph, PlacementProblem, Options, Measured | None]


class Pack(NamedTuple):
    """A column's x in the unit's one-row left-pack, with its reach to the left and the right."""

    at: int
    lead: int
    tail: int
    rooms: Lacks = ()  # what the gap before it lacks for the box of each arrow's fan, or of a stub (None)


class Edge(NamedTuple):
    """The right end of the segments so far: its x and the reach past it."""

    x: int
    reach: int


def left_pack(
    unit: BlockList,
    flow: FlowGraph,
    problem: PlacementProblem,
    options: Options,
    measured: Measured | None = None,
) -> dict[str, Pack]:
    """Pack of every column of the unit's blocks, taken in block order.

    measured (stage 7): its reserves widen the gaps, its rooms stand beside the pack (`Pack.rooms`).
    """
    on = (flow, anchor_folded(problem, options), options, measured)
    cols = tuple(c for b in unit.blocks for c in b.columns)
    spec = _spec(cols, unit.blocks, on)
    out: dict[str, Pack] = {}
    edge: Edge | None = None
    for block, here in segments(cols, unit.blocks):
        if not (here or (block is not None and block.seat != "none")):
            continue
        if block is None:
            packs, edge = _run(spec, here, edge)
        else:
            packs, edge = _card(spec, here or [block.anchor or ""], _card_width(block, here, unit, on), edge)
        out.update(packs)
    return out


def _spec(cols: Sequence[str], blocks: Sequence[Block], on: _On) -> RowSpec:
    """The row of `blocks`, with what stage 7 measured (`left_pack`)."""
    flow, problem, options, measured = on
    reserves, held = (measured.reserves, {"rooms": dict(measured.rooms)}) if measured else ({}, {})
    return replace(with_reserves(one_row(cols, blocks, flow, (problem, options)), reserves), **held)


def _card_width(block: Block, here: Sequence[str], unit: BlockList, on: _On) -> int:
    """The width of the card's own row with the boxes hung on it, a row per tier: `place_x` solves them in its row."""
    held = {b.anchor for b in unit.blocks}
    mine = [(tier, s) for foot, tier, s in hung_on_pins(on[0].stands, held) if foot == block.anchor]
    tier_of = {s.box: tier for tier, s in mine}
    tiers: dict[int, list[Block]] = {}
    for b in unit.blocks:
        if b.anchor in tier_of:
            tiers.setdefault(tier_of[b.anchor], []).append(b)
    rows = [_spec(tuple(c for b in tier for c in b.columns), tier, on) for tier in tiers.values()]
    return row_width(replace(_spec(here, (block,), on), hung=(rows, [s for _, s in mine])))


def _start(edge: Edge | None, left_reach: int, spec: RowSpec) -> int:
    """The x of a segment's entry node: after the previous segment's join, else at its own reach."""
    gap = left_reach if edge is None else join_gap(edge.reach, left_reach, spec.options)
    return (0 if edge is None else edge.x) + gap


def _run(spec: RowSpec, here: Sequence[str], edge: Edge | None) -> tuple[dict[str, Pack], Edge]:
    """A run of free columns, each `separation` after the one before."""
    lead = -extent(spec, here[0])[0]
    x = _start(edge, lead, spec)
    packs: dict[str, Pack] = {}
    prev: str | None = None
    for col in here:
        if prev is not None:
            x += separation(spec.pcs[prev], spec.pcs[col], spec.syms, spec.options) + reserve_extra(spec, prev, col)
        lo, hi = extent(spec, col)
        packs[col] = Pack(x, -lo, hi, tuple(room_lacks(spec, prev or col, col)))
        prev = col
    return packs, Edge(x, packs[here[-1]].tail)


def _card(spec: RowSpec, here: Sequence[str], width: int, edge: Edge | None) -> tuple[dict[str, Pack], Edge]:
    """A card is one segment as wide as its own row; its columns share its left edge."""
    x = _start(edge, 0, spec)
    return {c: Pack(x, 0, width) for c in here}, Edge(x + width, 0)
