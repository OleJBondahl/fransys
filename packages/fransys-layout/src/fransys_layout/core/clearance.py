"""One clearance predicate: which keep boxes a probe box hits (layout-0394)."""

from __future__ import annotations

from dataclasses import replace
from enum import StrEnum
from fractions import Fraction
from types import MappingProxyType
from typing import TYPE_CHECKING, Literal, NamedTuple

_ABSOLUTE = MappingProxyType({})
type Run = tuple[tuple[tuple[int, int], ...], Mapping[str, Sequence[tuple[int, int]]]]  # a wire's end points and each body owner's pin points

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Mapping, Sequence
    from collections.abc import Set as AbstractSet

    from .flow_values import Fan
    from .outputs import Placed
    from .values import Box


class KeepKind(StrEnum):
    """What a `Keep` is, and so what a probe may do to it: the one list of kinds the deciders of room read (RF5).

    `HANGING` only selects a page's hung boxes in `anchors.page_keeps`; each is kept as the kind `hangings.KEEP_KIND` gives it.
    """

    WIRE = "wire"
    BODY = "body"
    MARKER = "marker"
    TEXT = "text"
    ANCHOR = "anchor"
    FOOTPRINT = "footprint"
    KEEPOUT = "keepout"
    FOOT = "foot"
    OUTLINE = "outline"
    PIN = "pin"
    LEAD = "lead"
    DOT = "dot"
    HANGING = "hanging"


WALLS = (KeepKind.BODY, KeepKind.ANCHOR)  # what a wire and a reference's lead both never run through


class Keep(NamedTuple):
    """A box to keep clear of; `node` is the y node it hangs on, "" means y is absolute.

    `port` is the owner's port point on a marker or anchor box: the one cell the owner may enter.
    `ends` are the two end points of the wire a segment keep belongs to; a wire ending at a marker's origin is its own (own_end).
    """

    node: str
    box: Box
    kind: KeepKind
    owner: str
    net: str | None = None
    port: tuple[int, int] | None = None
    ends: tuple[tuple[int, int], ...] = ()
    pin: str | None = None  # the owner's pin an anchored item hangs on


def texts_meet(a: Box, b: Box) -> bool:
    """Whether two texts stand too close: shared interior, or end to end on one reading line (on y when both are turned)."""
    turned = a.h > a.w and b.h > b.w
    gap_x = max(a.x, b.x) - min(a.x + a.w, b.x + b.w)
    gap_y = max(a.y, b.y) - min(a.y + a.h, b.y + b.h)
    along, across = (gap_y, gap_x) if turned else (gap_x, gap_y)
    return along <= 0 and across < 0


def own_end(port: tuple[int, int], point: tuple[int, int]) -> bool:
    """True when `point` is the symbol's port point `port` (R535, layout-0395).

    The one test of where a wire of the owner's net may enter the owner's hard box: at its own port
    point only, never along the body. Test a wire's first or last point, not a point it passes.
    """
    return point == port


def _shrunk(lo: int, size: int, *, open_: bool) -> tuple[int, int]:
    """One axis of a keep; "open" takes one off each side, but a thin keep keeps its true extent (layout-0523)."""
    return (lo + 1, size - 2) if open_ and size > 1 else (lo, size)


def _hits(probe: Box, k: Keep, top: int, *, open_: bool) -> bool:
    """Edges closed on both axes: touching counts as a hit, unless `open_`."""
    b = k.box
    x, w = _shrunk(b.x, b.w, open_=open_)
    if not (x <= probe.x + probe.w and probe.x <= x + w):
        return False
    y, h = _shrunk(top, b.h, open_=open_)
    return y <= probe.y + probe.h and probe.y <= y + h


class Own(NamedTuple):
    """What the caller of `room` owns, so that it is no obstacle to the probe (RF5).

    `syms` are the owners skipped, but not a kind in `kept`; a wire with an end at `end` is the marker's own (own_end);
    `wire` = (its end points, each body owner's pin points) makes the probe a wire run, which meets a body as `through` says.
    """

    syms: AbstractSet[str] = frozenset()
    kept: AbstractSet[KeepKind] = frozenset()
    end: tuple[int, int] | None = None
    wire: Run | None = None


NOBODY = Own()


def _admits(k: Keep, probe: Box, own: Own) -> bool:
    """Whether the keep is an obstacle to the caller: not its own by owner, a body met as `through` says when the probe is a wire run."""
    if own.wire is not None and k.kind is KeepKind.BODY:
        return through((probe.x, probe.y), (probe.x + probe.w, probe.y + probe.h), k.box, own.wire[0], own.wire[1].get(k.owner, ()))
    return (k.owner not in own.syms or k.kind in own.kept) and not (own.end is not None and any(own_end(own.end, e) for e in k.ends))


def room(
    probe: Box,
    keeps: Sequence[Keep],
    edge: Literal["closed", "open", "tags"] = "closed",
    own: Own = NOBODY,
    *,
    y: Mapping[str, int] = _ABSOLUTE,
) -> tuple[Keep, ...]:
    """The keeps the probe hits, in input order: the one test of a box against what stands on the page (RF5).

    "open" lets touching edges clear (a thin keep keeps its extent); "tags" does so for a marker box only (layout-0591).
    `y` is each node's y, for a keep that hangs on one; `own` says which keeps are the caller's.
    """
    return tuple(
        k
        for k in keeps
        if _hits(probe, k, k.box.y + (y[k.node] if k.node else 0), open_=edge == "open" or (edge == "tags" and k.kind is KeepKind.MARKER))
        and _admits(k, probe, own)
    )


def _clip(lo: Fraction, hi: Fraction, p: int, q: int) -> tuple[Fraction, Fraction] | None:
    """Narrow the parameter span [lo, hi] of a segment by one box side (Liang-Barsky): None when it lies outside that side."""
    if p == 0:
        return (lo, hi) if q >= 0 else None
    r = Fraction(q, p)
    return (max(lo, r), hi) if p < 0 else (lo, min(hi, r))


def _apart(a: tuple[int, int], b: tuple[int, int], box: Box) -> bool:
    """True when the bounding box of the run a-b does not touch `box`: the quick no, by integer compares only (R6841)."""
    (x1, y1), (x2, y2) = a, b
    return max(x1, x2) < box.x or min(x1, x2) > box.x + box.w or max(y1, y2) < box.y or min(y1, y2) > box.y + box.h


def _meets(a: tuple[int, int], b: tuple[int, int], box: Box) -> bool:
    """True when the segment a-b has a positive-length part in the closed `box`; a corner or point touch has none."""
    if _apart(a, b, box):
        return False
    span: tuple[Fraction, Fraction] | None = (Fraction(0), Fraction(1))
    (x1, y1), (x2, y2) = a, b
    for p, q in ((x1 - x2, x1 - box.x), (x2 - x1, box.x + box.w - x1), (y1 - y2, y1 - box.y), (y2 - y1, box.y + box.h - y1)):
        span = span and _clip(*span, p, q)
    return span is not None and span[0] < span[1]


def through(a: tuple[int, int], b: tuple[int, int], box: Box, ends: tuple[tuple[int, int], ...], pins: Iterable[tuple[int, int]]) -> bool:
    """True when the wire run a-b (a wire with `ends`) passes the body `box`: through its interior or along its outline, at any angle.

    A zero-length touch is looks, and so is an edge run only at the run's own end pin (R1135, R1164); `pins` are the body's pin points.
    """
    if not _meets(a, b, box):
        return False
    x0, x1 = max(min(a[0], b[0]), box.x), min(max(a[0], b[0]), box.x + box.w)
    y0, y1 = max(min(a[1], b[1]), box.y), min(max(a[1], b[1]), box.y + box.h)
    edge = (x0 == x1 and x0 in (box.x, box.x + box.w)) or (y0 == y1 and y0 in (box.y, box.y + box.h))
    return not (edge and (hit := [p for p in pins if x0 <= p[0] <= x1 and y0 <= p[1] <= y1]) and all(p in ends for p in hit))


def through_interior(a: tuple[int, int], b: tuple[int, int], box: Box) -> bool:
    """True when the run a-b has positive length in the open interior `room(edge="open")` reads (`_shrunk`): an edge run is clear (layout-0472)."""
    (x, w), (y, h) = _shrunk(box.x, box.w, open_=True), _shrunk(box.y, box.h, open_=True)
    return not _apart(a, b, box) and _meets(a, b, replace(box, x=x, y=y, w=w, h=h))


def reach(pin_y: int, keeps: Iterable[Keep], side: str, gap: int) -> int:
    """Distance from a pin to the far edge of the farthest keep on `side`, plus gap; 0 for none."""
    below = side == "below"
    far = [max(0, k.box.y + k.box.h - pin_y) if below else max(0, pin_y - k.box.y) for k in keeps]
    return max(far) + gap if far else 0


def fan_own(fan: Fan, columns: Iterable[Iterable[str]] = ()) -> frozenset[str]:
    """The symbols a fan attaches to (R515), plus the cells of any `columns` given."""
    return frozenset(a.pin.sym for a in fan.attached).union(*map(frozenset, columns))


def footprint_keeps(cells: Iterable[tuple[str, str]], box: Box) -> Iterator[Keep]:
    """One footprint keep of `box` for each (y node, owner symbol) of `cells` (layout-0395)."""
    for node, owner in cells:
        yield Keep(node, box, KeepKind.FOOTPRINT, owner)


def pin_points(placed: Mapping[str, Placed]) -> dict[str, tuple[tuple[int, int], ...]]:
    """Each placed symbol's pin points (`Placed.pin_xy`), for `through` (R1239)."""
    return {s: tuple((q.x, q.y) for q in p.pin_xy) for s, p in placed.items()}
