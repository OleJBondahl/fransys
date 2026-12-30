"""The row graph: segments left to right, box pins spread to their columns, justify on.

One constraint graph per row. `solve_row` places a row on the page and `row_width` measures
it, so the stages that need a row's width ask here and never re-derive it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import pairwise
from typing import TYPE_CHECKING

from .constraints import Graph
from .errors import CoreError
from .flow_values import Lane
from .geometry import box_reach, cell_anchor, column_extent, pin_turn, pin_xy, stack_lane
from .node_names import HIGH, LOW, box_node, col_node, pin_node, slot_node
from .pack import attachments, lane_pins
from .pack_sep import placed_cells, separation
from .row_extent import grid_up
from .sides import SIDE_STEP
from .values import PinRef

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Mapping, Sequence

    from .flow_values import Block, Column, Rooms, Stand
    from .pack import Attached, LanePins, PlacedColumn
    from .sym_values import Sym
    from .values import Box, BoxSpec, Options

Reach = tuple[str, int]


@dataclass(frozen=True, slots=True)
class RowSpec:
    """One row: its columns, blocks and placed columns, with what the x graph reads.

    attach: column to (box, pin, lane offset); more_pins: its further box pins; hung: the rows on it, with their stands.
    reserves: a (left, right) pair to the tracks its gap must hold (stage 7); rooms: a pair to the boxes in its gap (`end_rooms`).
    """

    cols: tuple[str, ...]
    blocks: tuple[Block, ...]
    pcs: dict[str, PlacedColumn]
    syms: dict[str, Sym]
    options: Options
    attach: Attached
    pin_pitch: dict[tuple[str, str, str], int]  # a block's pin pitches, from the block's own columns (`pin_pitches`)
    reserves: dict[tuple[str, str], int] = field(default_factory=dict)
    more_pins: LanePins = field(default_factory=dict)
    rooms: Rooms = field(default_factory=dict)
    lead_extra: int = 0  # x kept free before the first column (an arrow at the row's left end)
    tail_extra: int = 0  # x kept free after the last column (an arrow at the right end)
    hung: Hung = ((), ())


def segments(cols: tuple[str, ...], blocks: tuple[Block, ...]) -> list[tuple[Block | None, list[str]]]:
    """A card is one segment; consecutive non-card blocks form one run of columns."""
    block_of = {c: b for b in blocks for c in b.columns}
    out: list[tuple[Block | None, list[str]]] = []
    for b in blocks:
        here = [c for c in cols if block_of.get(c) is b]
        if b.holds_box:
            out.append((b, here))
        elif here and out and out[-1][0] is None:
            out[-1][1].extend(here)
        elif here:
            out.append((None, here))
    return out


def extent(spec: RowSpec, col: str) -> tuple[int, int]:
    pc = spec.pcs[col]
    lanes = tuple(Lane(cells, off) for cells, off in zip(pc.lanes, pc.offsets, strict=True))
    return column_extent(spec.syms, lanes)


def _ends(spec: RowSpec, box: str) -> BoxSpec:
    """The box's body beyond its first and last pins (`lead`, `tail`), as its symbol draws them."""
    ends = spec.syms[box].box
    if ends is None:
        msg = f"{box} has no box spec, so it has no ends"
        raise CoreError(msg)
    return ends


def _sep(spec: RowSpec, a: str, b: str) -> int:
    return separation(spec.pcs[a], spec.pcs[b], spec.syms, spec.options)


def reserve_extra(spec: RowSpec, a: str, b: str) -> int:
    """The one home of what a reserved pair adds to its separation: a grid per track past one."""
    return spec.options.wiring_grid * max(spec.reserves.get((a, b), 1) - 1, 0)


def room_lacks(spec: RowSpec, a: str, b: str) -> Iterator[tuple[str | None, int]]:
    """Per box in the gap of a pair, its fan and what the gap lacks between its tap and the other column's wires and cells at its height (R7340)."""
    for fan, at, box in spec.rooms.get((a, b), ()):
        pc = spec.pcs[at.column or ""]
        # no turn: the room was measured on a cut whose pieces this one no longer has
        for i, cell in ((i, c) for lane in pc.lanes[at.lane : at.lane + 1] for i, c in enumerate(lane) if c.sym == at.pin.sym):
            sym = spec.syms[cell.sym]
            dx, dy = pin_xy(sym, cell, at.pin.pin)
            tap = pc.offsets[at.lane] - cell_anchor(sym, cell)[0] + dx
            top = stack_lane(spec.syms, pc.lanes[at.lane], spec.options)[0][i] + dy + box.y
            top += SIDE_STEP[pin_turn(sym, cell.orient, at.pin.pin).side][1] * spec.options.wire_min
            other = spec.pcs[b if at.column == a else a]
            ink = [c.soft for c in placed_cells(other, spec.syms, spec.options) if c.top < top + box.h and top < c.bottom]
            if at.column == a:
                gap = box.w + tap - min([*other.offsets, *(s.x for s in ink)])
            else:
                gap = box.w - tap + max([*other.offsets, *(s.x + s.w for s in ink)])
            yield fan, max(0, grid_up(gap - _sep(spec, a, b) - reserve_extra(spec, a, b), spec.options.wiring_grid))


def join_gap(prev_reach: int, left_reach: int, options: Options, extra: int = 0) -> int:
    """The one join of two segments: the reach past the left one, into the right one, a gap."""
    return prev_reach + left_reach + options.column_gap_min + extra


def build_row_graph(spec: RowSpec, extra: int, g: Graph | None = None) -> tuple[Graph, list[Reach]]:
    """Segments left to right; extra widens each gap between blocks and at the page edges (justify); returns right reaches."""
    g = Graph() if g is None else g
    prev: Reach | None = None
    rights: list[Reach] = []
    for block, here in segments(spec.cols, spec.blocks):
        left, right = _segment(g, spec, block, here, extra)
        gap = join_gap(prev[1], left[1], spec.options, extra) if prev else spec.options.margin.w + left[1] + spec.lead_extra + extra
        if prev:
            g.after(prev[0], left[0], gap)
        else:
            g.at_least(left[0], gap)
        prev = right
        rights.append(right)
    _reserve(g, spec, extra)
    return g, rights


def _segment(g: Graph, spec: RowSpec, block: Block | None, here: Sequence[str], extra: int) -> tuple[Reach, Reach]:
    """Constrain one segment; its left and right node with the reach past each."""
    if block is not None:
        _card(g, spec, block, here)
        return (slot_node(block.id, LOW), 0), (slot_node(block.id, HIGH), 0)
    _run(g, spec, here, extra)
    return (col_node(here[0]), -extent(spec, here[0])[0]), (
        col_node(here[-1]),
        extent(spec, here[-1])[1],
    )


def _spread(spec: RowSpec, a: str, b: str, extra: int) -> int:
    """The justify extra of a pair of columns: between blocks only (ROW-SPREAD)."""
    block_of = {c: block.id for block in spec.blocks for c in block.columns}
    return extra if block_of[a] != block_of[b] else 0


def _reserve(g: Graph, spec: RowSpec, extra: int) -> None:
    """A reserved pair keeps its separation, the justify extra and a grid per extra track.

    A pair not both in this row is skipped (a block moved to another row), and so is one the row now orders the other way (a re-cut swapped it).
    """
    at = {c: i for i, c in enumerate(spec.cols)}
    for (a, b), tracks in sorted(spec.reserves.items()):
        if tracks > 1 and a in at and b in at and at[a] < at[b]:
            g.after(
                col_node(a),
                col_node(b),
                _sep(spec, a, b) + _spread(spec, a, b, extra) + reserve_extra(spec, a, b),
            )
    for a, b in (p for p in spec.rooms if p[0] in at and p[1] in at and at[p[0]] < at[p[1]]):  # a room holds the extra: the larger, never the sum
        for _, lack in room_lacks(spec, a, b):
            g.after(col_node(a), col_node(b), _sep(spec, a, b) + reserve_extra(spec, a, b) + lack)


def _run(g: Graph, spec: RowSpec, cols: Sequence[str], extra: int) -> None:
    """Chain neighbours at their separation."""
    for a, b in pairwise(cols):
        g.after(col_node(a), col_node(b), _sep(spec, a, b) + _spread(spec, a, b, extra))


def _card(g: Graph, spec: RowSpec, block: Block, cols: Sequence[str]) -> None:
    """Pins in marking order per edge at least the pitch apart; each attached column on its pin."""
    box = block.anchor or ""
    edge_of = dict(block.pin_edges)
    for edge in spec.options.card_edges:
        _pin_chain(g, spec, box, [p for p, e in block.pin_edges if e == edge], 0)
        _run(
            g,
            spec,
            [c for c in cols if c in spec.attach and edge_of.get(spec.attach[c][1], "") == edge],
            0,
        )
    _card_columns(g, spec, block.id, box, cols)
    _pair_pins(g, spec, box, block)
    lead, tail = box_reach(spec.syms[box])
    g.after(slot_node(block.id, LOW), box_node(box, LOW), lead)
    g.after(box_node(box, HIGH), slot_node(block.id, HIGH), tail)
    ends = _ends(spec, box)
    dx = {p.id: p.dx for p in spec.syms[box].pins}
    for pin, room in ends.tail.items():  # the body ends its room past every pin, as it is drawn: moved from the pin, idle from its symbol's offset
        moved = edge_of.get(pin) in spec.options.card_edges
        node, least = (pin_node(box, pin), room) if moved else (box_node(box, LOW), ends.past(pin, dx[pin] - min(dx.values())))
        g.after(node, box_node(box, HIGH), least)


def _pair_pins(g: Graph, spec: RowSpec, box: str, block: Block) -> None:
    """The k-th held pin of the head edge and of the foot edge share one x, up to the shorter edge (BOX-SIDES).

    A held pin is one a one-pin column stands on; no other pin counts, so hiding idle pins moves no
    pair. Pairing is a preference (layout-0341).
    """
    held = {spec.attach[c][1] for c in block.columns if c in spec.attach and c not in spec.more_pins}
    rows = [[p for p, e in block.pin_edges if e == edge and p in held] for edge in spec.options.card_edges]
    for a, b in zip(*rows, strict=False):
        g.equal(pin_node(box, a), pin_node(box, b))


def _card_columns(g: Graph, spec: RowSpec, block: str, box: str, cols: Sequence[str]) -> None:
    for c in cols:
        if c in spec.attach and spec.options.box_pins != "fixed":
            g.equal(col_node(c), pin_node(box, spec.attach[c][1]), spec.attach[c][2])
            for pin, offset in spec.more_pins.get(c, ()):
                g.equal(col_node(c), pin_node(box, pin), offset)
        lo, hi = extent(spec, c)
        g.after(slot_node(block, LOW), col_node(c), -lo)
        g.after(col_node(c), slot_node(block, HIGH), hi)


def _one_column(held: tuple[str, Attached, LanePins], box: str, a: str, b: str) -> bool:
    """Two pins one column stands on: the lane offset sets their distance, no pitch edge. `held`: box_pins, attach, more_pins."""
    box_pins, attach, more_pins = held
    if box_pins == "fixed":
        return False
    for col, (of, first, _) in attach.items():
        pins = {first, *(p for p, _ in more_pins.get(col, ()))}
        if of == box and a in pins and b in pins:
            return True
    return False


def solved_pins(blocks: Iterable[Block], columns: tuple[Column, ...], options: Options) -> frozenset[PinRef]:
    """The box pins whose pitch is solved: `_pin_chain` sets an edge beside them, and none beside them is two pins on one column."""
    by_id = {b.id: b for b in blocks}
    held = options.box_pins, attachments(columns, by_id), lane_pins(columns, by_id)
    solved, fixed = set[PinRef](), set[PinRef]()
    for block in by_id.values():
        box = block.anchor or ""
        for edge in options.card_edges:
            for a, b in pairwise([p for p, e in block.pin_edges if e == edge]):
                (fixed if _one_column(held, box, a, b) else solved).update((PinRef(box, a), PinRef(box, b)))
    return frozenset(solved - fixed)


def pin_pitches(spec: RowSpec, split_boxes: Mapping[tuple[str, str], Box] = frozendict()) -> dict[tuple[str, str, str], int]:
    """(box, pin, next pin) to its pitch: the column's reach plus a grid where one pin holds a column and the other none, else the minimum.

    Never below the symbol's own pin spacing (STRAIGHT, KEEP-OUT). A block's value, so a cut window never changes it.
    A split leg's box between the two pins (`split_boxes`, by box and pin) stands clear of the other pin by a grid (MARKER-FREE-SIDE).
    """
    out: dict[tuple[str, str, str], int] = {}
    for block in spec.blocks:
        box = block.anchor or ""
        held = {pin: col for col, (b, pin, _) in spec.attach.items() if b == box}
        dx = {p.id: p.dx for p in spec.syms[box].pins} if block.anchor else {}
        for edge in spec.options.card_edges:
            for a, b in pairwise([p for p, e in block.pin_edges if e == edge]):
                out[box, a, b] = dx[b] - dx[a]
                if (a in held) != (b in held):
                    lo, hi = extent(spec, held[a] if a in held else held[b])
                    out[box, a, b] = max(out[box, a, b], (hi if a in held else -lo) + spec.options.wiring_grid)
                right, left = split_boxes.get((box, a)), split_boxes.get((box, b))
                if reach := max(right.x + right.w if right else 0, -left.x if left else 0, 0):
                    out[box, a, b] = max(out[box, a, b], reach + spec.options.wiring_grid)
    return out


def _pin_chain(g: Graph, spec: RowSpec, box: str, pins: Sequence[str], extra: int) -> None:
    ends = _ends(spec, box)
    for a, b in pairwise(pins):
        if _one_column((spec.options.box_pins, spec.attach, spec.more_pins), box, a, b):
            continue
        if spec.options.box_pins == "fixed":
            g.equal(pin_node(box, a), pin_node(box, b), spec.pin_pitch[box, a, b])
        else:
            g.after(pin_node(box, a), pin_node(box, b), spec.pin_pitch[box, a, b] + extra)
    if pins:
        g.after(box_node(box, LOW), pin_node(box, pins[0]), ends.lead)


type Hung = tuple[Sequence[RowSpec], Sequence[Stand]]  # the rows hung on a row, and the stands that wire them to it


def _solve(spec: RowSpec, extra: int) -> tuple[dict[str, int], int] | None:
    """The solved x per node and the right edge; None when the constraints contradict.

    Hung rows share the graph: each its own chain, each wire of a stand an equality (BOX-BY-ITS-PINS), no extra gap.
    """
    g = Graph()
    rows = [(row, gap, build_row_graph(row, gap, g)[1]) for row, gap in ((spec, extra), *((h, 0) for h in spec.hung[0]))]
    wired = [g.equal(pin_node(s.box, p), pin_node(s.host or "", q)) for s in spec.hung[1] for p, q in s.wires]
    for s in spec.hung[1]:  # a hung box's body hugs its pins: left packing would leave it at the margin
        ends = _ends(spec, s.box)
        wired.append(g.equal(box_node(s.box, LOW), pin_node(s.box, ends.order[0]), ends.lead))
    x = g.solve() if all(wired) else None
    if x is None:
        return None
    return x, max(max(x[node] + reach for node, reach in rights) + row.tail_extra + gap for row, gap, rights in rows)


def row_width(spec: RowSpec) -> int:
    """The width of the row's packed graph without the left margin: what stages 2, 4 and 7 ask."""
    base = _solve(spec, 0)
    if base is None:
        msg = "contradictory x constraints"
        raise CoreError(msg)
    return base[1] - spec.options.margin.w


def _widest_extra(spec: RowSpec, page_w: int) -> int:
    """The largest extra gap, in whole grids, whose row still ends inside the page margin."""
    grid = spec.options.wiring_grid
    lo, hi = 0, page_w // grid
    while lo < hi:
        mid = (lo + hi + 1) // 2
        trial = _solve(spec, mid * grid)
        if trial is not None and trial[1] <= page_w - spec.options.margin.w:
            lo = mid
        else:
            hi = mid - 1
    return lo * grid


def solve_row(spec: RowSpec, page_w: int) -> tuple[dict[str, int], int]:
    """Left-packed x, then the widest uniform extra gap that still fits the page (justify).

    Returns the positions and the overflow: G past the page's right margin, 0 when the row fits.
    A row wider than the page comes back left-packed; stage 5 turns an overflow into a finding.
    """
    base = _solve(spec, 0)
    if base is None:
        msg = "contradictory x constraints"
        raise CoreError(msg)
    overflow = max(0, base[1] - (page_w - spec.options.margin.w))
    best = _solve(spec, _widest_extra(spec, page_w))
    return (best[0] if best else base[0]), overflow
