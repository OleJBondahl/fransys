"""The placed-column type: a column as it stands on a page, and which columns hang on a card.

pack_sep.py gives the separation of two placed columns, pack_row.py the row graph over them.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import pairwise
from typing import TYPE_CHECKING, NamedTuple

from .flow_values import Cell
from .geometry import pin_of
from .node_names import CELL
from .values import PinRef

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping

    from .flow_values import Block, Column
    from .sym_values import Sym
    from .values import Orientation, PagePlan, RowPlan

Attached = dict[str, tuple[str, str, int]]
LanePins = dict[str, tuple[tuple[str, int], ...]]


@dataclass(frozen=True, slots=True)
class PlacedColumn:
    """A column as it stands on the page: lanes of cells after any edge flip, and its row."""

    id: str
    lanes: tuple[tuple[Cell, ...], ...]
    offsets: tuple[int, ...]
    row: int
    flipped: bool


def cell_node(col: str, lane: int, index: int) -> str:
    """The graph node of one cell."""
    return f"{CELL}{col}:{lane}:{index}"


def _flipped_lane(back: tuple[Cell, ...], turn: Orientation) -> tuple[Cell, ...]:
    """Cells already reversed, each turned; a hold stays with the gap it opens, so it moves up."""
    above = (0, *(c.hold for c in back[:-1]))
    return tuple(Cell(c.sym, turn if c.orient == "R0" else "R0", c.bottom_pin, c.top_pin, hold=h) for c, h in zip(back, above, strict=True))


def flip_column(column: Column, *, flip: bool, turn: Orientation, row: int = 0) -> PlacedColumn:
    """An attached column on the other edge stands reversed, each cell turned where allowed."""
    offsets = tuple(ln.offset for ln in column.lanes)
    if not flip:
        lanes = tuple(ln.cells for ln in column.lanes)
        return PlacedColumn(column.id, lanes, offsets, row, flipped=False)
    lanes = tuple(_flipped_lane(tuple(reversed(ln.cells)), turn) for ln in column.lanes)
    return PlacedColumn(column.id, lanes, tuple(-o for o in offsets), row, flipped=True)


def attachments(cols: tuple[Column, ...], blocks: Mapping[str, Block]) -> Attached:
    """Attached column to (box, pin, lane offset) from its box-pin ends.

    Only a column a card block lists: a spilled column (CARD_OVERFULL) places as a free column.
    """
    holder = {c: b.anchor for b in blocks.values() if b.holds_box for c in b.columns}
    out: Attached = {}
    for c in cols:
        first = next(_boxpin_ends(c, holder), None)
        if first is not None:
            out[c.id] = first
    return out


def _boxpin_ends(c: Column, holder: Mapping[str, str | None]) -> Iterator[tuple[str, str, int]]:
    """(box, pin, lane offset) of each box-pin end of a column on its holding card."""
    for b in c.box_pins:
        if holder.get(c.id) == b.pin.sym:
            yield b.pin.sym, b.pin.pin, c.lanes[b.lane].offset


def lane_pins(cols: tuple[Column, ...], blocks: Mapping[str, Block]) -> LanePins:
    """The further box pins a column's other lanes stand on, past the one `attachments` names.

    The pin pitch is then the lane offset. A further pin at an offset already stood on, or one
    the card's marking order cannot put there, is left to the card's pitch (R391, layout-0691).
    """
    cards = {c: b for b in blocks.values() if b.holds_box for c in b.columns}
    holder = {c: b.anchor for c, b in cards.items()}
    out: LanePins = {}
    for c in cols:
        ends = list(_boxpin_ends(c, holder))
        on = {pin: off for _, pin, off in ends[:1]}
        for _, pin, off in ends[1:]:
            if pin not in on and off not in on.values() and _in_marking_order(cards[c.id], on | {pin: off}):
                on[pin] = off
        if len(on) > 1:
            out[c.id] = tuple(on.items())[1:]
    return out


def _in_marking_order(card: Block, on: Mapping[str, int]) -> bool:
    """Whether the card can hold its pins at these offsets: on each edge they are neighbours, rising in marking order, unless it is the whole edge."""
    for edge in {e for _, e in card.pin_edges}:
        row = [p for p, e in card.pin_edges if e == edge]
        at = [i for i, p in enumerate(row) if p in on]
        if len(at) < len(row) and any(j != i + 1 or on[row[j]] < on[row[i]] for i, j in pairwise(at)):
            return False
    return True


def box_edge(blocks: Mapping[str, Block], row: RowPlan, box: str, pin: str) -> str | None:
    """The edge of `box` that `pin` uses in this row: the card block anchored at `box` answers, else None."""
    for b in row.blocks:
        if blocks[b].anchor == box:
            return dict(blocks[b].pin_edges).get(pin)
    return None


class Faces(NamedTuple):
    """Where a box's pin edge is read from, which edge a foot end meets and how a flipped cell turns."""

    blocks: Mapping[str, Block]
    syms: Mapping[str, Sym]
    foot: str
    turn: Orientation


def placed_columns(plan: PagePlan, columns: Mapping[str, Column], attach: Attached, faces: Faces) -> dict[str, PlacedColumn]:
    """Flip an attached column so its box-pin end faces the box: a head end hangs below the box's used edge, a foot end above it."""
    out: dict[str, PlacedColumn] = {}
    for r, row in enumerate(plan.rows):
        for col in row.columns:
            flip = False
            if col in attach:
                box, pin, _ = attach[col]
                edge = box_edge(faces.blocks, row, box, pin) or pin_of(faces.syms[box], pin).side
                at_head = any(e.pin == PinRef(box, pin) for e in columns[col].heads)
                flip = (edge != faces.foot) == at_head  # a head end flips on a north edge, a foot end on a south one
            out[col] = flip_column(columns[col], flip=flip, turn=faces.turn, row=r)
    return out
