"""Stage 7's input to the cut: sizes read off a placement, in place of stage 4's estimates.

`Measured` is a value: the tracks each column pair's gap holds and the height of each block.
`cut_pages(..., measured=m)` packs rows with the reserves and cuts them with the heights;
`measured=None` leaves the cut as it was (layout-0298).
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING

from .arrow_reserve import legs_x
from .pack_row import row_width
from .rowspec import one_row

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

    from .arrow_reserve import RowReserve
    from .cut_costs import Item
    from .flow_values import Block, CutResult, FlowGraph, Rooms
    from .outputs import Placements
    from .values import Options, PlacementProblem


@dataclass(frozen=True, slots=True)
class Measured:
    """What stage 7 measured off the placement.

    reserves: (left, right column) to tracks; heights: whole block id to its extent in G;
    columns: column id to the extent of that column's own rows.
    """

    reserves: Mapping[tuple[str, str], int] = field(default_factory=dict)
    heights: Mapping[str, int] = field(default_factory=dict)
    columns: Mapping[str, int] = field(default_factory=dict)
    rises: Mapping[str, tuple[int, int]] = field(default_factory=dict)
    """A column or block id to (the placed row it stood in, its offset from that row's top)."""
    arrows: Mapping[str | tuple[str, str], RowReserve] = field(default_factory=dict)
    """A card's box id to what its row keeps free in G (`block_reserves`): the cut must see it."""
    rows: Mapping[RowKey, tuple[int, int]] = field(default_factory=dict)
    """A window's `row_key` to the (need width, band height) placement gave it, the larger over the rounds (R2000)."""
    rooms: Rooms = field(default_factory=dict)  # `end_rooms`


type RowKey = tuple[tuple[str, ...], tuple[str, ...]]


def placed_rows(rows: Mapping[RowKey, tuple[int, int]], cut: CutResult, placement: Placements) -> dict[RowKey, tuple[int, int]]:
    """`rows` with each placed row's (need width, band height), the larger of this and the rounds before (R1673: the rounds end)."""
    out = dict(rows)
    for plan, page in zip(cut.spec.pages, placement.pages, strict=True):
        for row, (_, width), (top, bottom) in zip(plan.rows, page.rows, page.bands, strict=True):
            key = (row.columns, row.blocks)
            old = out.get(key, (0, 0))
            out[key] = (max(old[0], width), max(old[1], bottom - top))
    return out


def row_key(items: Sequence[Item]) -> RowKey:
    """A window of items as the row plan keeps it: its columns (the bare ones left out) and its distinct blocks, in order."""
    return tuple(it.column for it in items if not it.bare), tuple(dict.fromkeys(it.block for it in items))


def measured_blocks(seq: Sequence[Item], by_id: Mapping[str, Block], measured: Measured) -> tuple[tuple[Item, ...], dict[str, Block]]:
    """The items and blocks with a measured block's height in place of the estimate.

    A column that is not part of a whole block takes its own measured height, never its block's,
    A whole block's row is its block extent.
    """
    own = measured.columns
    at = {key: {"row": row, "rise": rise} for key, (row, rise) in measured.rises.items()}
    items = tuple(replace(it, height=own[it.column], **at.get(it.column, {})) if not it.whole and it.column in own else it for it in seq)
    heights = measured.heights
    blocks = {k: replace(b, height_est=heights[k], **at.get(k, {})) if k in heights else b for k, b in by_id.items()}
    return items, blocks


def block_widths(
    blocks: Iterable[Block],
    flow: FlowGraph,
    problem: PlacementProblem,
    options: Options,
    arrows: Mapping[str | tuple[str, str], RowReserve],
) -> dict[str, int]:
    """The width of each fan and column block: its columns' row as they stand in `flow`, and the legs of its arrows (R1618, R5490).

    The one home of a block's width: the cut's wrap test reads it, so it is never stored on the block.
    """
    return {
        b.id: row_width(one_row(b.columns, (b,), flow, (problem, options))) + legs_x(arrows, b.anchor or b.id, b.columns)
        for b in blocks
        if b.fan is not None or b.kind == "column"
    }
