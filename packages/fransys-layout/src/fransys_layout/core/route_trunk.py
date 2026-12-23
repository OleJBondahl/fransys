"""Stage 6 trunks: the trunk line, one drop per attachment on its row and risers."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING

from .arrow_reserve import leg_pins
from .band import lane_offset, lane_rows
from .clearance import Own, fan_own, pin_points, room
from .errors import CoreError
from .flow_values import is_bundle
from .outputs import Wire
from .route_env import Drawn, Rise, Unlaid, hard_keeps, pin_point
from .values import Box

if TYPE_CHECKING:
    from collections.abc import Collection, Sequence

    from .flow_values import Attach, Fan
    from .outputs import Trunk
    from .route_env import RouteEnv
    from .values import XY, PinRef, WireKind

Held = tuple["Attach", "XY"]


@dataclass(frozen=True, slots=True)
class Line:
    """A trunk with its fan: the net its wires carry and the y of each of its lane lines."""

    fan: Fan
    trunk: Trunk
    net: str
    grid: int

    def y_of(self, lane: int) -> int:
        """A bundle lane j stands its band row's steps below the trunk's first line (R505)."""
        if not self.fan.bundled:
            return self.trunk.y
        return self.trunk.y + lane_offset(lane_rows(self.trunk.lane_ends)[lane], self.grid)

    def member(self, lane: int) -> str:
        """The net a drop to lane j carries: the member's id in a bundle, else the fan's net."""
        return self.fan.nets[lane] if self.fan.bundled else self.net

    def placed(self) -> tuple[tuple[int, int] | None, ...]:
        """The placed ends of each lane line."""
        return self.trunk.lane_ends if self.fan.bundled else ((self.trunk.x0, self.trunk.x1),)


class TrunkError(CoreError):
    """A bundle's attachment names a lane index its fan has no net for."""


def _check_poles(fan: Fan) -> None:
    """Every attachment of a bundle names a lane index with a lane line and a net; else raise."""
    room = min(fan.lanes, len(fan.nets))
    for a in fan.attached:
        if fan.bundled and a.pole >= room:
            msg = (
                f"bundle {fan.id}: {a.pin.sym} {a.pin.pin} is on pole {a.pole}, but the bundle "
                f"has {fan.lanes} lanes and {len(fan.nets)} nets ({', '.join(fan.nets)}); every "
                "pole of a bundle needs a net: give the missing pole's net to the bundle"
            )
            raise TrunkError(msg)


def drop_kind(fan: Fan, a: Attach) -> WireKind:
    """A box pin that drives the trunk rises to it; every other attachment drops."""
    return "riser" if a.column is None and a not in fan.legs else "drop"


def plain_drop(line: Line, a: Attach, xy: XY, lane: int) -> tuple[Wire, ...]:
    """The attachment's straight drop to the line of its lane; none when it already sits on it."""
    y = line.y_of(lane)
    if xy[1] == y:
        return ()
    return (Wire(line.member(lane), line.trunk.page, (xy, (xy[0], y)), drop_kind(line.fan, a)),)


def _foreign_body(env: RouteEnv, fan: Fan, xy: XY, y: int) -> bool:
    """The drop from pin xy to y passes a foreign footprint or any body but at its own pin."""
    cols = {a.column for a in fan.attached if a.column}
    own = fan_own(
        fan,
        ([c.sym for ln in col.lanes for c in ln.cells] for col in env.columns if col.id in cols),
    )
    return bool(room(Box(xy[0], min(xy[1], y), 0, abs(y - xy[1])), hard_keeps(env), own=Own(own, wire=((xy,), pin_points(env.placed)))))


def drop_or_rise(env: RouteEnv, line: Line, a: Attach, xy: XY, lane: int) -> Drawn:
    """The straight drop, or a rise for A* when its vertical passes a foreign body."""
    y = line.y_of(lane)
    if xy[1] != y and _foreign_body(env, line.fan, xy, y):
        return Drawn(rises=(Rise(line.member(lane), a.pin, xy, (xy[0], y), drop_kind(line.fan, a)),))
    return Drawn(wires=plain_drop(line, a, xy, lane))


def _placed_attachments(env: RouteEnv, line: Line, row: tuple[int, int]) -> list[Held]:
    """Attachments of the fan standing on this trunk's row and within its x range.

    One of another row belongs to that row's trunk, and one on another page to that page's: both
    are skipped by design, never a finding.
    """
    out = []
    for a in line.fan.attached:
        xy = pin_point(env, a.pin.sym, a.pin.pin)
        if xy is not None and line.trunk.x0 <= xy[0] <= line.trunk.x1 and row[0] <= xy[1] <= row[1]:
            out.append((a, xy))
    return out


def _live_ends(
    line: Line,
    lost: Collection[tuple[str, PinRef]],
    at: tuple[int, tuple[int, int] | None],
    legs: Sequence[int] = (),
    standing: tuple[Collection[int], Collection[int]] | None = None,
) -> tuple[int, int] | None:
    """Lane j's drawn ends: each side from its outermost live tap (`Trunk.reach`), reaching every leg and arrow end on it; None when none.

    `at` is the lane j and its placed ends; `legs` the x each leg and each reference end of the lane leaves from. `standing` the (left, right) poles
    that still end at a cut end: a reach end held at an arrow that is withdrawn falls back to its tap's x; None: every arrow stands.
    """
    j, placed = at
    mine = [r for r in line.trunk.reach if r.lane == j]
    if placed is None or not mine:
        return placed
    live = [(r, r.at if r.arrowed and standing and j not in standing[r.side] else r.end) for r in mine if (line.member(j), r.pin) not in lost]
    lo = min(((r.at, end) for r, end in live if r.side == 0), default=None)  # the outermost live tap: the least x
    hi = max(((r.at, end) for r, end in live if r.side == 1), default=None)
    ends = (lo[1], hi[1]) if lo and hi else None
    if not legs:
        return ends
    return (min(ends[0], *legs), max(ends[1], *legs)) if ends else (min(legs), max(legs))


def arrow_taps(env: RouteEnv, line: Line) -> list[tuple[int, int]]:
    """The lane and x of each reference end of the trunk: it stands on the lane end it cuts, on either side (R875)."""
    t, placed = line.trunk, line.placed()
    sides = enumerate(env.standing.get((t.page, t.fan, t.row), ()))
    return [(j, end[side]) for side, poles in sides for j in poles if j < len(placed) and (end := placed[j])]


def _drawn_lane_ends(env: RouteEnv, line: Line, lost: Collection[tuple[str, PinRef]]) -> tuple[tuple[int, int] | None, ...]:
    """Per lane the ends its trunk line is drawn to: from its outermost live tap to the other, past every leg and reference end (R3982)."""
    t = line.trunk
    legs = [(pole if line.fan.bundled else 0, env.leg_lines[t.fan, t.row, pin][0][0]) for pole, pin in leg_pins(line.fan, env.legs, t.row)]
    standing = env.standing.get((t.page, t.fan, t.row), (frozenset[int](), frozenset[int]()))
    legs += arrow_taps(env, line)
    return tuple(_live_ends(line, lost, (j, p), [x for lane, x in legs if lane == j], standing) for j, p in enumerate(line.placed()))


def _trunk_line(env: RouteEnv, line: Line, lost: Collection[tuple[str, PinRef]]) -> tuple[Wire, ...]:
    """The trunk's lines: one per lane of a bundle, from its first live tap to its last; else one.

    A line with ends on one x is not drawn (symdef draws no run of no length).
    """
    t, ends = line.trunk, _drawn_lane_ends(env, line, lost)
    if not line.fan.bundled:
        return (Wire(line.net, t.page, ((ends[0][0], t.y), (ends[0][1], t.y)), "trunk"),) if ends[0] and ends[0][0] != ends[0][1] else ()
    return tuple(
        Wire(line.member(j), t.page, ((x0, line.y_of(j)), (x1, line.y_of(j))), "trunk", lane=j)
        for j, e in enumerate(ends)
        if e is not None and e[0] != e[1]
        for x0, x1 in (e,)
    )


def _leg_wires(env: RouteEnv, line: Line, lost: Collection[tuple[str, PinRef]]) -> tuple[Wire, ...]:
    """The leg of each one-sided pin of the trunk: out from the cut x along its lane, then down below the bundle (ONE-SIDED-PIN)."""
    t = line.trunk
    return tuple(
        Wire(line.member(pole), t.page, tuple(dict.fromkeys(env.leg_lines[t.fan, t.row, pin])), "straight")
        for pole, pin in leg_pins(line.fan, env.legs, t.row)
        if (line.member(pole), pin) not in lost
    )


def _lone_lanes(trunk: Trunk, placed: Sequence[Held]) -> frozenset[int]:
    """Lanes with one tap on this row and no length while another lane is drawn: its drop joins nothing (BUNDLE-LANE-END)."""
    if not is_bundle(trunk.lanes) or not any(e and e[0] != e[1] for e in trunk.lane_ends):
        return frozenset()  # one tap on the page: a TRUNK_END copy stands where its drop ends
    taps = Counter(a.pole for a, _ in placed)
    return frozenset(j for j, e in enumerate(trunk.lane_ends) if taps[j] == 1 and e is not None and e[0] == e[1])


def _lost_taps(env: RouteEnv) -> set[tuple[str, PinRef]]:
    """The (net, pin) pair of each pin of each lost conductor."""
    return {(k[0], p) for k in env.lost if not isinstance(k, Unlaid) for p in k[1]} | {(env.net_of[p], p) for p in env.carried if p in env.net_of}


def _lines(env: RouteEnv, line: Line) -> tuple[Drawn, set[tuple[str, PinRef]]]:
    """The trunk lines and legs of the conductors not lost, and the lost (net, pin) pairs."""
    lost = _lost_taps(env)
    return Drawn(wires=_trunk_line(env, line, lost) + _leg_wires(env, line, lost)), lost


def _fan_of(env: RouteEnv, trunk: Trunk) -> Fan:
    """The trunk's fan, with every attachment's pole checked; a trunk with no fan is a bug to report."""
    if (fan := env.fans.get(trunk.fan)) is None:
        msg = f"trunk of fan {trunk.fan} has no fan in the flow, so it is not drawn: report it"
        raise CoreError(msg)
    _check_poles(fan)
    return fan


def trunk_wires(env: RouteEnv, trunk: Trunk) -> Drawn:
    """The trunk line, one drop per attachment on its row; a bundle's lane j drops from line j.

    A bundle's trunk carries the bundle id; each drop carries its member's id (layout-0297, D.7).
    """
    fan = _fan_of(env, trunk)
    line = Line(fan, trunk, fan.id if fan.bundled else fan.nets[0], env.options.wiring_grid)
    out, lost = _lines(env, line)
    lone = _lone_lanes(trunk, placed := _placed_attachments(env, line, env.bands[trunk.row]))
    for a, xy in placed:
        if (line.member(a.pole), a.pin) in lost:
            continue  # a lost conductor lays no drop (R2146)
        if a.pole not in lone or (trunk.fan, trunk.row, a.pin) in env.leg_lines:  # a leg leaves the tap: its drop stays (R2211)
            out += drop_or_rise(env, line, a, xy, a.pole)
    return out
