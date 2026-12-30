"""The diagram frame's channels: the room between two adjacent columns, tracks and cuts.

A pair is column `c` and `c + 1` (None after the last). Its channel is drawn when both share a
sheet; when a sheet ends between them it is a cut, and the pair's `trail` and `lead` zones apply.
"""

from collections import defaultdict
from dataclasses import dataclass, replace
from heapq import heappop, heappush
lazy from collections.abc import Mapping, Sequence

from fransys_layout.engines.overview.lanes.frame_values import FrameChannel, FrameCut, FrameTrack
from fransys_layout.engines.overview.lanes.plan_channel import plan_channel
from fransys_layout.engines.overview.sizes import (
    jump_room,
    label_room,
    tab_reach,
)
from fransys_layout.geometry import Direction
lazy from fransys_layout.engines.overview.lanes.arrange import Joint
lazy from fransys_layout.engines.overview.lanes.frame_values import FrameEnd
lazy from fransys_layout.engines.overview.place_frames import Sides
lazy from fransys_layout.engines.overview.sheet_values import DiagramFacts, Ident

type Ends = Mapping[tuple[Ident, Direction], Sequence[FrameEnd]]


@dataclass(frozen=True, slots=True)
class Pair:
    """Columns `left` and `left + 1`: lines between, same-column lines of `left`, the rooms."""

    left: int
    right: int | None
    lines: tuple[int, ...]
    same: tuple[int, ...]
    same_tracks: tuple[int, ...]
    tab_l: int
    tab_r: int
    label: int
    near_l: int  # the room of the jump stubs and markers on the left column, and on the right one
    near_r: int
    cut_label: int
    marker: int
    tracks: tuple[FrameTrack, ...]
    count: int
    pitch: int
    pad: int
    same_first: bool = False
    margins: int = 0  # the margins of the place frames in this channel, inside tab_l and tab_r
    gap: int = 0  # tracks left free past the same-column tracks, so a frame edge stands between them and the rest

    @property
    def width(self) -> int:
        """The channel's width (rule 6): two page pads when nothing is routed or stubbed in it."""
        if not (self.lines or self.same or self.near_l or self.near_r):
            return 2 * self.pad + self.margins
        last = max([self.count + max(self.same_tracks, default=0) + self.gap, *(t.track for t in self.tracks)])
        right = max(self.label, self.near_r) + self.tab_r if self.right else 0
        return self.tab_l + max(self.label, self.near_l) + (last + 1) * self.pitch + right

    @property
    def trail(self) -> int:
        """The room right of the left column: its channel's width, or a cut's stub zone."""
        if self.right is None:
            return self.width
        if not (self.lines or self.same or self.near_l or self.near_r):
            return self.pad + self.margins
        near = self.near_l + (self.marker if self.same else 0)  # same-column tracks stand past near_l, so the marker clears it
        return self.tab_l + max(self.label + self.marker, near) + (max(self.same_tracks, default=0) + self.gap) * self.pitch

    @property
    def lead(self) -> int:
        """The room right of a sheet's start before the right column when this pair is cut."""
        room = self.tab_r + max(self.cut_label + self.marker, self.near_r)
        return self.pad + (room if self.lines or self.near_l or self.near_r else self.margins)


def tab_room(boxes: Sequence[Ident], ends: Ends, side: Direction) -> int:
    """The widest tab reach on `side` of any of `boxes`, 0 when none has a tab."""
    reach = (tab_reach(e.tab) for b in boxes for e in ends.get((b, side), ()) if e.tab is not None)
    return max(reach, default=0)


def _tracks(nets: Sequence[tuple[int, int, int]], *, pitch: int) -> tuple[tuple[FrameTrack, ...], int] | None:
    """The plan of the runs `(line, left y, right y)` of a channel as tracks and their count, or None."""
    plan = plan_channel(
        list(nets),
        spans=True,
        pitch=pitch,
    )
    if plan is None:
        return None
    runs = tuple(FrameTrack(line=n.core, part=n.part, left_y=n.top, right_y=n.bottom, track=t) for n, t in zip(plan.nets, plan.tracks, strict=True))
    return runs, plan.count


@dataclass(frozen=True, slots=True)
class Routing:
    """What decides which lines a channel holds: the marker lines, each skipping line's lane y and the frame margins."""

    jumps: Sequence[int]
    lanes: Mapping[int, int]
    sides: Sides


@dataclass(frozen=True, slots=True)
class Context:
    """What every pair reads: columns, joints, ends, each end's y by (line, box), label widths."""

    columns: Sequence[Sequence[Ident]]
    joints: Sequence[Joint]
    ends: Ends
    line_y: Mapping[tuple[int, Ident], int]
    labels: Sequence[int]
    markers: Sequence[int]
    share: bool
    pitch: int
    pad: int
    routing: Routing
    nest: bool = False


def _span(line_y: Mapping[tuple[int, Ident], int], j: Joint) -> tuple[int, int]:
    """The y span of a same-column line, top first."""
    a, b = line_y[j.line, j.left], line_y[j.line, j.right]
    return (min(a, b), max(a, b))


def _nested_tracks(spans: Sequence[tuple[int, int]], *, share: bool) -> tuple[int, ...]:
    """Tracks by span length, shortest first, so a span lies outside every span it contains.

    Without `share` each span has its own track. With it a span takes the lowest track outside
    what it contains and free of every overlapping span already placed.
    """
    order = sorted(range(len(spans)), key=lambda k: (spans[k][1] - spans[k][0], spans[k]))
    found = [0] * len(spans)
    for n, k in enumerate(order):
        a, b = spans[k]
        before = order[:n]
        inside = [found[o] for o in before if a <= spans[o][0] and spans[o][1] <= b]
        busy = {found[o] for o in before if spans[o][0] <= b and a <= spans[o][1]}
        track = n + 1 if not share else max(inside, default=0) + 1
        while share and track in busy:
            track += 1
        found[k] = track
    return tuple(found)


def same_tracks(spans: Sequence[tuple[int, int]], *, share: bool, nest: bool = False) -> tuple[int, ...]:
    """Each span's track, 1 nearest the column: its own, or with `share` the fewest that fit.

    Spans that overlap (or touch) never share a track; greedy by start is optimal for intervals.
    With `nest` a span outside another's track holds the outer track (`_nested_tracks`).
    """
    if nest:
        return _nested_tracks(spans, share=share)
    if not share:
        return tuple(range(1, len(spans) + 1))
    free: list[int] = []  # the end of the last span on each track
    found = [0] * len(spans)
    for k in sorted(range(len(spans)), key=lambda k: spans[k]):
        track = next((t for t, end in enumerate(free) if end < spans[k][0]), len(free))
        free[track : track + 1] = [spans[k][1]]
        found[k] = track + 1
    return tuple(found)


def _struck(r: FrameTrack, runs: Sequence[FrameTrack], ys: frozenset[int], first: int) -> bool:
    """Whether run `r`'s stretch into the next column lies along a line's stretch from the left.

    That is a same-column stub (it reaches past every track below `first`) or another line's
    left stretch at `r`'s end y that reaches past `r`'s track.
    """
    if r.track < first and r.right_y in ys:
        return True
    return any(o.line != r.line and o.left_y == r.right_y and o.track > r.track for o in runs)


def _apart(runs: Sequence[FrameTrack], ys: frozenset[int], first: int) -> tuple[FrameTrack, ...]:
    """The runs, each that a stretch from the left lies along moved to its own track from `first`.

    Moving it beyond the stretch's track makes the two meet only where they cross (LEGACY-B3 L12).
    Every track is below `first`, so a moved run can newly strike only the runs that end at its left y.
    """
    out, left, right = list(runs), defaultdict(list), defaultdict(list)
    for i, r in enumerate(runs):
        left[r.left_y].append(r)
        right[r.right_y].append(i)
    todo = [i for i, r in enumerate(runs) if _struck(r, left[r.right_y], ys, first)]
    held = set(todo)
    for free in range(first, first + len(runs)):
        if not todo:
            break
        i = heappop(todo)
        held.remove(i)
        r = out[i] = replace(out[i], track=free)
        new = [j for j in right[r.left_y] if out[j].line != r.line and j not in held]
        for j in new:
            heappush(todo, j)
        held.update(new)
    return tuple(out)


def _net(j: Joint, c: int, where: Mapping[Ident, int], ctx: Context) -> tuple[int, int, int]:
    """Line `j`'s run through the channel right of column `c`: its y at the left and right, its lane's where it runs on past the channel."""
    left = ctx.line_y[j.line, j.left] if where[j.left] == c else ctx.routing.lanes[j.line]
    lands = j.line not in ctx.routing.lanes or where[j.right] - 1 == c
    right = ctx.line_y[j.line, j.right] if lands else ctx.routing.lanes[j.line]
    return j.line, left, right


def _plan(
    nets: Sequence[tuple[int, int, int]], same: Sequence[Joint], gap: int, ctx: Context
) -> tuple[tuple[FrameTrack, ...], int, tuple[int, ...]] | None:
    """The between tracks, their count and the same-column tracks of a pair, or None."""
    planned = _tracks(nets, pitch=ctx.pitch)
    if planned is None:
        return None
    runs, count = planned
    spans = [_span(ctx.line_y, j) for j in same]
    own = same_tracks(spans, share=ctx.share, nest=ctx.nest)
    if ctx.nest:
        runs = tuple(replace(t, track=t.track + max(own, default=0) + gap) for t in runs)  # past the same-column lines' tracks
    ys = frozenset(y for span in spans for y in span)
    return _apart(runs, ys, count + max(own, default=0) + gap + 1), count, own


def _between(c: int, where: Mapping[Ident, int], ctx: Context) -> list[Joint]:
    """The lines with a run in the channel right of column `c`: those starting there, and the lanes landing there."""
    starting = [j for j in ctx.joints if not j.same and where[j.left] == c and j.line not in ctx.routing.jumps]
    return starting + [j for j in ctx.joints if j.line in ctx.routing.lanes and where[j.left] < c == where[j.right] - 1]


def _pair(c: int, ctx: Context) -> Pair | None:
    """The pair of column `c` and the next, or None when its channel cannot be planned."""
    columns, jumps = ctx.columns, ctx.routing.jumps
    where = {b: i for i, col in enumerate(columns) for b in col}
    between = _between(c, where, ctx)
    same = [j for j in ctx.joints if j.same and where[j.left] == c]
    right = c + 1 if c + 1 < len(columns) else None
    closes, opens = ctx.routing.sides.closes[c], ctx.routing.sides.opens[c + 1] if right is not None else 0
    gap = closes // ctx.pitch + 1 if same and closes else 0
    planned = _plan([_net(j, c, where, ctx) for j in between], same, gap, ctx)
    if planned is None:
        return None
    tab_r = tab_room(columns[c + 1], ctx.ends, Direction.W) if right is not None else 0
    landing = [j for j in ctx.joints if j.line in jumps and where[j.right] - 1 == c]
    stubs = [j for j in ctx.joints if j.line in jumps and where[j.left] == c]
    wide = max((ctx.labels[j.line] for j in (*between, *landing)), default=0)
    widest = max((ctx.labels[j.line] for j in (*between, *same)), default=0)
    return Pair(
        left=c,
        right=right,
        lines=tuple(j.line for j in between),
        same=tuple(j.line for j in same),
        same_tracks=planned[2],
        tab_l=tab_room(columns[c], ctx.ends, Direction.E) + closes,
        tab_r=tab_r + opens,
        margins=closes + opens,
        gap=gap,
        label=label_room(widest),
        near_l=jump_room((ctx.labels[j.line], ctx.markers[j.line]) for j in stubs),
        near_r=jump_room((ctx.labels[j.line], ctx.markers[j.line]) for j in landing),
        cut_label=label_room(wide),
        marker=max((ctx.markers[j.line] for j in (*between, *landing, *stubs)), default=0),
        tracks=planned[0],
        count=planned[1],
        pitch=ctx.pitch,
        pad=ctx.pad,
        same_first=ctx.nest,
    )


def build_pairs(
    facts: DiagramFacts,
    columns: Sequence[Sequence[Ident]],
    joints: Sequence[Joint],
    ends: Ends,
    routing: Routing,
) -> tuple[Pair, ...] | None:
    """Every pair, left to right, or None when any channel cannot be planned."""
    line_y = {(e.line, box): e.y for (box, _), found in ends.items() for e in found}
    labels = [line.label_width for line in facts.lines]
    ctx = Context(
        columns=columns,
        joints=joints,
        ends=ends,
        line_y=line_y,
        labels=labels,
        markers=[line.marker_w for line in facts.lines],
        share=facts.share_tracks,
        pitch=facts.track_pitch,
        pad=facts.page_pad,
        nest=facts.nest_same,
        routing=routing,
    )
    pairs = [_pair(c, ctx) for c in range(len(columns))]
    return None if None in pairs else tuple(p for p in pairs if p is not None)


def to_channel(pair: Pair, start: int) -> FrameChannel:
    """The pair's channel, starting at `start`, the left column's right edge."""
    return FrameChannel(
        left=pair.left,
        right=pair.right,
        start=start,
        tab_l=pair.tab_l,
        tab_r=pair.tab_r,
        label=max(pair.label, pair.near_l),
        lines=pair.lines,
        same=pair.same,
        same_tracks=pair.same_tracks,
        tracks=pair.tracks,
        count=pair.count,
        width=pair.width,
        pitch=pair.pitch,
        same_first=pair.same_first,
    )


def to_cut(pair: Pair, left_sheet: int) -> FrameCut:
    """The pair as a cut between `left_sheet` and the next sheet."""
    return FrameCut(
        left=pair.left,
        right=pair.left + 1,
        left_sheet=left_sheet,
        lines=pair.lines,
        same=pair.same,
        same_tracks=pair.same_tracks,
        tab_l=pair.tab_l,
        tab_r=pair.tab_r,
        label=max(pair.label, pair.near_l),
        left_zone=pair.trail,
        start=pair.pad,
        pitch=pair.pitch,
    )
