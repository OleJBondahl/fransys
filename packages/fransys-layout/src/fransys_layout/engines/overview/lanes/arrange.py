"""The diagram frame's boxes: lines oriented, boxes sized and stacked, ends ordered.

A line leaves the left box's east edge and enters the right box's west edge; a same-column line
leaves both east edges. Ends sit `attach_pitch` apart, ordered by the far box's top then line.
"""

from collections import Counter
from dataclasses import dataclass
lazy from collections.abc import Callable, Mapping

from fransys_layout.core import grid_up
from fransys_layout.engines.overview.lanes.frame_values import FrameEnd
from fransys_layout.engines.overview.place_frames import bottom_room, top_room
from fransys_layout.engines.overview.sizes import (
    TEXT_LEAD,
    TEXT_PAD,
    G,
    attach_pitch,
)
from fransys_layout.geometry import WIRING_GRID, Direction
lazy from fransys_layout.engines.overview.sheet_values import BoxFacts, DiagramFacts, Ident


@dataclass(frozen=True, slots=True)
class Joint:
    """Line `line` with its `left` and `right` boxes (a, b when same column) and their tabs."""

    line: int
    left: Ident
    right: Ident
    left_tab: int | None
    right_tab: int | None
    same: bool


@dataclass(frozen=True, slots=True)
class RawEnd:
    """One end before it has a y: its line, box, the far box, the side and the tab text width."""

    line: int
    box: Ident
    far: Ident
    side: Direction
    tab: int | None
    same: bool = False


def orient(facts: DiagramFacts, column_of: Mapping[Ident, int]) -> tuple[Joint, ...]:
    """Each line as a joint: the box in the lower column is left, ties a."""
    joints = []
    for i, line in enumerate(facts.lines):
        flip = column_of[line.b] < column_of[line.a]
        a, b, ta, tb = line.a, line.b, line.tab_a, line.tab_b
        left, right, lt, rt = (b, a, tb, ta) if flip else (a, b, ta, tb)
        same = column_of[a] == column_of[b]
        joints.append(Joint(line=i, left=left, right=right, left_tab=lt, right_tab=rt, same=same))
    return tuple(joints)


def raw_ends(joints: tuple[Joint, ...]) -> tuple[RawEnd, ...]:
    """Both ends of every joint, in line order."""
    ends = []
    for j in joints:
        right_side = Direction.E if j.same else Direction.W
        ends.append(RawEnd(j.line, j.left, j.right, Direction.E, j.left_tab, j.same))
        ends.append(RawEnd(j.line, j.right, j.left, right_side, j.right_tab, j.same))
    return tuple(ends)


def box_width(box: BoxFacts) -> int:
    """The box's own width on the grid: its widest text and the padding either side."""
    return grid_up(max(box.text_widths, default=0) + 2 * TEXT_PAD, WIRING_GRID)


def box_height(box: BoxFacts, ends: int, text_height: int) -> int:
    """The height that fits the texts and `ends` ends (plus one pitch) on its busier side."""
    n = len(box.text_widths)
    text = n * text_height + max(n - 1, 0) * TEXT_LEAD + 2 * TEXT_PAD
    return grid_up(max(text, (ends + 1) * attach_pitch(text_height)), WIRING_GRID)


def end_floor(text_height: int) -> int:
    """The least distance between two ends of a box edge: a tab text high, on the grid."""
    return max(G, grid_up(text_height, WIRING_GRID))


def heights(facts: DiagramFacts, ends: tuple[RawEnd, ...]) -> dict[Ident, int]:
    """Each box's height from the busier of its two sides; a flat column box grows to fit them."""
    count = Counter((e.box, e.side) for e in ends)
    floor = end_floor(facts.text_height)
    out = {}
    for b in facts.boxes:
        busier = max(count[b.box, Direction.E], count[b.box, Direction.W])
        if facts.row_height and b.box in facts.column:
            out[b.box] = max(facts.row_height, grid_up((busier + 1) * floor, WIRING_GRID))
        else:
            out[b.box] = box_height(b, busier, facts.text_height)
    return out


def stack(columns: tuple[tuple[Ident, ...], ...], height: Mapping[Ident, int], facts: DiagramFacts) -> dict[Ident, int] | None:
    """Each box's y, columns centred on the tallest; None when the tallest does not fit."""
    totals = [sum(height[b] for b in col) + facts.row_gap * (len(col) - 1) for col in columns]
    tallest = max(totals, default=0)
    top = top_room(facts)
    if tallest + top + bottom_room(facts) + 2 * facts.page_pad > facts.height:
        return None
    y: dict[Ident, int] = {}
    for col, total in zip(columns, totals, strict=True):
        cursor = facts.page_pad + top + grid_up((tallest - total) // 2, WIRING_GRID)
        for box in col:
            y[box] = cursor
            cursor += height[box] + facts.row_gap
    return y


def step(box_high: int, count: int, pitch: int, floor: int) -> int:
    """The distance between a side's `count` ends: `pitch`, or less to fit in `box_high`.

    Never under `floor`.
    """
    return min(pitch, max(floor, box_high // (count + 1) // G * G))


def _nested_key(e: RawEnd, own: int, y: Mapping[Ident, int]) -> tuple[int, int, int]:
    """Order for `nest`: same-column lines to boxes above, other lines, same-column lines below.

    Same-column lines go nearest-first above and farthest-first below, so spans nest.
    """
    if not e.same:
        return (1, y[e.far], e.line)
    return (0, -y[e.far], e.line) if y[e.far] < own else (2, -y[e.far], e.line)


def _key(y: Mapping[Ident, int], box: Ident, *, nest: bool) -> Callable[[RawEnd], tuple[int, ...]]:
    """The sort key of a side's ends: the far box's top then line, or `_nested_key`."""
    if nest:
        return lambda e: _nested_key(e, y[box], y)
    return lambda e: (y[e.far], e.line)


def place_ends(
    ends: tuple[RawEnd, ...],
    y: Mapping[Ident, int],
    height: Mapping[Ident, int],
    text_height: int,
    *,
    nest: bool = False,
) -> dict[tuple[Ident, Direction], tuple[FrameEnd, ...]]:
    """The ends of each box side, ordered by the far box's top then line, with their y.

    A box too low for its ends at `attach_pitch` spaces them evenly, on the grid, inside it,
    never closer than a text height. `nest` orders same-column ends by `_nested_key`.
    """
    groups: dict[tuple[Ident, Direction], list[RawEnd]] = {}
    for e in ends:
        groups.setdefault((e.box, e.side), []).append(e)
    pitch, floor = attach_pitch(text_height), end_floor(text_height)
    return {
        (box, side): tuple(
            FrameEnd(
                line=e.line,
                side=side,
                y=y[box] + step(height[box], len(group), pitch, floor) * (k + 1),
                tab=e.tab,
            )
            for k, e in enumerate(sorted(group, key=_key(y, box, nest=nest)))
        )
        for (box, side), group in groups.items()
    }
