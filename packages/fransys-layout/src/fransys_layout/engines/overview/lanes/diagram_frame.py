"""The diagram placer's frame: boxes, line ends, channels, sheets and cuts from the facts.

`build_frame` is pure and deterministic; None means the diagram cannot be placed on its sheet.
"""

from dataclasses import dataclass, replace
lazy from collections.abc import Callable, Mapping, Sequence

from fransys_layout.engines.overview.columns import assign_columns, column_columns
from fransys_layout.engines.overview.lanes.arrange import (
    Joint,
    box_width,
    heights,
    orient,
    place_ends,
    raw_ends,
    stack,
)
from fransys_layout.engines.overview.lanes.diagram_channels import Routing, build_pairs, to_channel, to_cut
from fransys_layout.engines.overview.lanes.frame_values import (
    Frame,
    FrameBox,
    FrameColumn,
    FrameLane,
    FrameSheet,
)
from fransys_layout.engines.overview.order import order_columns, sorted_by
from fransys_layout.engines.overview.place_frames import (
    Sides,
    bottom_room,
    chains,
    framed_columns,
    lanes,
    sides,
    top_room,
    widened,
)
from fransys_layout.engines.overview.sheets import split_sheets
from fransys_layout.geometry import Direction
lazy from fransys_layout.engines.overview.lanes.arrange import RawEnd
lazy from fransys_layout.engines.overview.lanes.diagram_channels import Pair
lazy from fransys_layout.engines.overview.lanes.frame_values import FrameEnd
lazy from fransys_layout.engines.overview.sheet_values import DiagramFacts, Ident


@dataclass(frozen=True, slots=True)
class Stacked:
    """The columns of a diagram with their joints, box heights and y, and each side's ends."""

    columns: tuple[tuple[Ident, ...], ...]
    breaks: frozenset[int]
    joints: tuple[Joint, ...]
    height: Mapping[Ident, int]
    y: Mapping[Ident, int]
    ends: Mapping[tuple[Ident, Direction], tuple[FrameEnd, ...]]


def _oriented(facts: DiagramFacts, columns: tuple[tuple[Ident, ...], ...]) -> tuple[tuple[Joint, ...], tuple[RawEnd, ...], dict[Ident, int]]:
    joints = orient(facts, {b: c for c, col in enumerate(columns) for b in col})
    raw = raw_ends(joints)
    return joints, raw, heights(facts, raw)


def _fit(
    columns: tuple[tuple[Ident, ...], ...], height: Mapping[Ident, int], room: int, gap: int
) -> tuple[tuple[tuple[Ident, ...], ...], frozenset[int]]:
    """A column taller than `room` is cut between boxes; each rest starts a sheet. Returns the columns and those starts."""
    out: list[tuple[Ident, ...]] = []
    breaks: set[int] = set()
    for col in columns:
        piece: list[Ident] = []
        used = 0
        for box in col:
            if piece and used + gap + height[box] > room:
                out.append(tuple(piece))
                breaks.add(len(out))
                piece, used = [], -gap
            piece.append(box)
            used += gap + height[box]
        out.append(tuple(piece))
    return tuple(out), frozenset(breaks)


def _columns_heights(
    facts: DiagramFacts,
) -> tuple[tuple[tuple[Ident, ...], ...], frozenset[int], tuple[Joint, ...], tuple[RawEnd, ...], dict[Ident, int]]:
    """The columns, the sheet-starting ones, joints, raw ends and box heights of a diagram (rules 1 to 4)."""
    ids = tuple(b.box for b in facts.boxes)
    joined = [(line.a, line.b) for line in facts.lines]
    if facts.frames:
        stand = framed_columns(ids, joined, chains(facts))
    else:
        stand = column_columns(ids, joined, facts.column, facts.left) if facts.column else assign_columns(ids, joined)
    columns = order_columns(stand, joined, {b: i for i, b in enumerate(ids)}, facts.column)
    room = facts.height - 2 * facts.page_pad - top_room(facts) - bottom_room(facts)
    cut, breaks = _fit(columns, _oriented(facts, columns)[2], room, facts.row_gap)
    return cut, breaks, *_oriented(facts, cut)


def _jumps(joints: Sequence[Joint], columns: Sequence[Sequence[Ident]], breaks: frozenset[int]) -> tuple[int, ...]:
    """The lines that skip a column across a sheet start: each ends in a reference marker on both sheets."""
    where = {b: c for c, col in enumerate(columns) for b in col}
    return tuple(j.line for j in joints if where[j.right] - where[j.left] > 1 and any(where[j.left] < f <= where[j.right] for f in breaks))


def _stacked(facts: DiagramFacts) -> Stacked | None:
    """Columns, orientation, sizes, stacking and ends (rules 1 to 5), or None if too tall."""
    columns, breaks, joints, raw, height = _columns_heights(facts)
    y = stack(columns, height, facts)
    if y is None:
        return None
    ends = place_ends(raw, y, height, facts.text_height, nest=facts.nest_same)
    return Stacked(columns=columns, breaks=breaks, joints=joints, height=height, y=y, ends=ends)


def _column(c: int, x: int, width: int, facts: DiagramFacts, stacked: Stacked) -> FrameColumn:
    """Column `c` at `x`: each box at its y with its east then west ends."""
    dashed = {b.box: b.dashed for b in facts.boxes}
    ends = stacked.ends
    boxes = tuple(
        FrameBox(
            box=b,
            dashed=dashed[b],
            x=x,
            y=stacked.y[b],
            width=width,
            height=stacked.height[b],
            ends=(*ends.get((b, Direction.E), ()), *ends.get((b, Direction.W), ())),
        )
        for b in stacked.columns[c]
    )
    return FrameColumn(index=c, x=x, width=width, boxes=boxes)


def _sheets(
    split: Sequence[Sequence[tuple[int, int]]],
    pairs: Sequence[Pair],
    column: Callable[[int, int], FrameColumn],
) -> Frame:
    """The sheets of `split` with the channels inside them and the cuts between them."""
    sheets, cuts = [], []
    for number, sheet in enumerate(split, start=1):
        cols = tuple(column(c, x) for c, x in sheet)
        channels = [to_channel(pairs[c.index], c.x + c.width) for c in cols[:-1]]
        end = cols[-1]
        if end.index == len(pairs) - 1:
            channels.append(to_channel(pairs[end.index], end.x + end.width))
        else:
            cuts.append(to_cut(pairs[end.index], number))
        sheets.append(FrameSheet(number=number, columns=cols, channels=tuple(channels)))
    return Frame(sheets=tuple(sheets), cuts=tuple(cuts))


def _skips(facts: DiagramFacts, stacked: Stacked, where: Mapping[Ident, int], jumps: Sequence[int]) -> list[tuple[int, Ident, Ident]]:
    """The lines a framed diagram runs in a lane: they skip a column and end in no marker, shortest first."""
    found = [j for j in stacked.joints if facts.frames and not j.same and where[j.right] - where[j.left] > 1 and j.line not in jumps]
    by_line = {j.line: (j.line, j.left, j.right) for j in found}
    spans = {j.line: [where[j.right] - where[j.left]] for j in found}
    rank = {line: n for n, line in enumerate(by_line)}
    reference = tuple(range(len(stacked.columns)))  # the reference rows: span n is row n
    return [by_line[line] for line in sorted_by(tuple(by_line), reference, spans, rank)]


@dataclass(frozen=True, slots=True)
class _Placed:
    """One try at a frame: the channels, the columns on their sheets, the lanes, and what the next try changes."""

    pairs: tuple[Pair, ...]
    split: tuple[tuple[tuple[int, int], ...], ...]
    lanes: Mapping[int, int]
    jumps: Sequence[int]
    widths: tuple[int, ...]


def _place(facts: DiagramFacts, stacked: Stacked, jumps: Sequence[int], widths: tuple[int, ...], beside: Sides) -> _Placed | None:
    """One try with `jumps` as markers and columns `widths` wide, or None when it cannot be placed."""
    where = {b: c for c, col in enumerate(stacked.columns) for b in col}
    skips = _skips(facts, stacked, where, jumps)
    found, low = lanes(facts, skips, {b: stacked.y[b] + stacked.height[b] for b in where})
    if found and low > facts.height - facts.page_pad:
        jumps, found, skips = (*jumps, *found), {}, []  # no room for the lanes: marker pairs (R7419)
    pairs = build_pairs(facts, stacked.columns, stacked.joints, stacked.ends, Routing(jumps, found, beside))
    split = None if pairs is None else split_sheets(widths, pairs, facts, stacked.breaks, beside)
    if pairs is None or split is None:
        return None
    sheet_of = {c: n for n, sheet in enumerate(split) for c, _ in sheet}
    cut = tuple(line for line, a, b in skips if sheet_of[where[a]] != sheet_of[where[b]])
    return _Placed(pairs, split, found, (*jumps, *cut), widened(facts, stacked.columns, split, widths))


def build_frame(facts: DiagramFacts) -> Frame | None:
    """The frame of one diagram, or None when it cannot be placed (too tall, too wide, no plan).

    A lane that a sheet break crosses becomes a marker pair, and a title wider than its frame widens a column: both place again.
    """
    stacked = _stacked(facts)
    if stacked is None:
        return None
    jumps = _jumps(stacked.joints, stacked.columns, stacked.breaks)
    by_box = {b.box: b for b in facts.boxes}
    widths = tuple(max(box_width(by_box[b]) for b in col) for col in stacked.columns)
    beside = sides(facts, stacked.columns)
    while (placed := _place(facts, stacked, jumps, widths, beside)) and (placed.jumps, placed.widths) != (jumps, widths):
        jumps, widths = placed.jumps, placed.widths
    if placed is None:
        return None
    made = _sheets(placed.split, placed.pairs, lambda c, x: _column(c, x, widths[c], facts, stacked))
    return replace(made, jumps=jumps, lanes=tuple(FrameLane(line=i, y=y) for i, y in placed.lanes.items()))
