"""The diagram placer's frame: boxes, line ends, channels and cuts per sheet, all in G.

Coordinates are from a sheet's content corner (0, 0) and multiples of `WIRING_GRID`. Lines are
indexes into `DiagramFacts.lines`; columns are numbered from 0 over the whole diagram.
"""

from fransys_layout.engines.overview.sheet_values import Ident
from fransys_layout.engines.overview.sizes import tab_reach
from fransys_layout.geometry import Direction
from fransys_model.kernel import value


def edge_x(x: int, width: int, side: Direction, reach: int) -> int:
    """The x `reach` out from a box's `side` edge: where a line, or a tab's outer edge, touches."""
    return x + width + reach if side is Direction.E else x - reach


@value
class FrameEnd:
    """A line's end on a box edge: `y` is where the line attaches, `tab` the tab's text width."""

    line: int
    side: Direction  # E or W; both ends of a same-column line are E
    y: int
    tab: int | None  # None: no tab, the line touches the box edge


@value
class FrameBox:
    """A box and its ends: east ends top to bottom, then west ends top to bottom."""

    box: Ident
    dashed: bool
    x: int
    y: int
    width: int
    height: int
    ends: tuple[FrameEnd, ...]

    def touch_x(self, end: FrameEnd) -> int:
        """Where the line touches: the box edge, or the outer edge of the end's tab."""
        return edge_x(self.x, self.width, end.side, 0 if end.tab is None else tab_reach(end.tab))


@value
class FrameColumn:
    """A column on one sheet: `index` over the diagram, left edge `x`, the uniform box `width`."""

    index: int
    x: int
    width: int
    boxes: tuple[FrameBox, ...]


@value
class FrameTrack:
    """One run in a channel: line `line` (half `part`, 0 whole, 1 upper, 2 lower) on track `track`.

    `left_y` and `right_y` are the run's ends in y; a jogged core is two runs meeting at a jog y.
    """

    line: int
    part: int
    left_y: int
    right_y: int
    track: int


@value
class FrameChannel:
    """The room right of column `left` on a sheet; `right` is the next column, None after the last.

    From `start`: `tab_l`, `label`, tracks 1..`count`, the `same` lines on the tracks after them
    (`same_tracks[k]` of `same[k]`), `label`, `tab_r`. `lines` run between `left` and `right`.
    """

    left: int
    right: int | None
    start: int
    tab_l: int
    tab_r: int
    label: int
    lines: tuple[int, ...]
    same: tuple[int, ...]
    same_tracks: tuple[int, ...]
    tracks: tuple[FrameTrack, ...]
    count: int
    width: int
    pitch: int
    same_first: bool = False  # the `same` lines hold tracks 1.., `tracks` count after them

    def track_x(self, track: int) -> int:
        """The x of track `track` (1 first), left of the right column's tabs."""
        return self.start + self.tab_l + self.label + track * self.pitch


@value
class FrameCut:
    """Where column `left` ends a sheet and column `right` starts the next; no channel is drawn.

    `lines` cross it, `same` are `left`'s same-column lines; `label` is the widest of both. The
    zone is `tab_l`, `label`, marker on `left_sheet`; marker, `label`, `tab_r` from the page pad right.
    """

    left: int
    right: int
    left_sheet: int
    lines: tuple[int, ...]
    same: tuple[int, ...]
    same_tracks: tuple[int, ...]
    tab_l: int
    tab_r: int
    label: int
    left_zone: int
    start: int  # the page pad, where the right sheet's markers begin
    pitch: int


@value
class FrameSheet:
    """One sheet, numbered from 1 left to right: its columns and the channels between them."""

    number: int
    columns: tuple[FrameColumn, ...]
    channels: tuple[FrameChannel, ...]


@value
class FrameLane:
    """The y of the run a line takes under the boxes it skips."""

    line: int
    y: int


@value
class Frame:
    """Everything the router and labeller need: the sheets and the cuts between them."""

    sheets: tuple[FrameSheet, ...]
    cuts: tuple[FrameCut, ...]
    jumps: tuple[int, ...] = ()  # lines that skip a column across a sheet start: a marker on each sheet
    lanes: tuple[FrameLane, ...] = ()  # each line that skips a column inside one sheet

    def ends_of(self, line: int) -> tuple[tuple[int, FrameBox, FrameEnd], ...]:
        """Each end of line `line` as (sheet number, its box, the end), in sheet order."""
        return tuple(
            (sheet.number, box, end)
            for sheet in self.sheets
            for column in sheet.columns
            for box in column.boxes
            for end in box.ends
            if end.line == line
        )
