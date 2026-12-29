"""The one fit test of a marker box: every keep, with the page and the row band as hard limits (R1331, R1333)."""

from __future__ import annotations

from typing import TYPE_CHECKING, NamedTuple

from .clearance import KeepKind, Own, room
from .geometry import inside
from .occupancy import cells_between
from .values import Box, Size

if TYPE_CHECKING:
    from collections.abc import Collection, Sequence

    from .clearance import Keep
    from .values import PinRef


class Limits(NamedTuple):
    """The hard limits of a marker box: the page `area` less a `margin` each side (OUT_OF_PAGE's `inside`) and the y-`band` of its row (R1333).

    `drawn` is the box a tag stretches to (R543); the page test reads it as well.
    """

    area: Size
    band: tuple[int, int] | None = None
    margin: tuple[int, int] = (0, 0)
    drawn: Box | None = None


def _within(box: Box, limits: Limits) -> bool:
    """Whether `box` lies in the page less its `margin` on all four sides (closed once a margin is set) and in the row band."""
    (mx, my), (top, bottom) = limits.margin, limits.band or (box.y, box.y + box.h)
    shifted, room = Box(box.x - mx, box.y - my, box.w, box.h), Size(limits.area.w - 2 * mx, limits.area.h - 2 * my)
    return inside(shifted, room, edge="closed" if mx or my else "open") and top <= box.y and box.y + box.h <= bottom


def fit(
    box: Box,
    keeps: Sequence[Keep],
    own: Own,
    limits: Limits | None,
    port: PinRef | None = None,
) -> tuple[Keep, ...] | None:
    """None when `box`, or the `limits.drawn` box it stretches to (R543, OUT_OF_PAGE), leaves the `limits`; else the keeps it hits, `()` when it fits.

    Keeps `own` names are skipped, a wire ending at `own.end` too; of the anchors only the one on `port`, the marker's own pin, is.
    """
    if limits and (not _within(box, limits) or (limits.drawn is not None and not inside(limits.drawn, limits.area))):
        return None
    hit = room(box, keeps, edge="tags", own=own)
    return (
        *(k for k in hit if k.kind != KeepKind.ANCHOR),
        *room(box, [k for k in keeps if k.kind == KeepKind.ANCHOR and (port is None or (k.owner, k.pin) != (port.sym, port.pin))], edge="open"),
    )


def _across(k: Keep, run: Box) -> bool:
    """Whether the wire `k` runs across `run` (horizontal or vertical alike), not along it and not ending on it."""
    b = k.box
    if k.kind != KeepKind.WIRE:
        return False
    if run.h == 0:
        return b.w == 0 and b.y < run.y < b.y + b.h
    return b.h == 0 and b.x < run.x < b.x + b.w


def _inside(k: Keep, end: tuple[int, int], grid: int) -> bool:
    """Whether `end` stands in a grid cell of the foreign wire `k`: Occupancy's end-cell rule, for either orientation."""
    b = k.box
    return k.kind == KeepKind.WIRE and (end[0] // grid, end[1] // grid) in cells_between((b.x, b.y), (b.x + b.w, b.y + b.h), grid)


def may_cross(run: Box, end: tuple[int, int], keeps: Sequence[Keep], own: Collection[str], grid: int) -> bool:
    """True when the run may be drawn to `end` (R1023): it meets only foreign wires across it, and `end` stands a cell clear of every foreign wire."""
    # owner 2026-10-29: a marker is never crossed, even by its own fan (R1790)
    foreign = [k for k in keeps if k.owner not in own or k.kind == KeepKind.MARKER]
    if any(not _across(k, run) for k in room(run, foreign)):
        return False
    return not any(_inside(k, end, grid) for k in foreign)
