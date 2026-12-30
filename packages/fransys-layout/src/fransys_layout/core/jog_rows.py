"""The bend row of each level of a jog nest, kept off the rows the page already holds (R428)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .clearance import KeepKind, Own, room
from .values import Box

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

    from .clearance import Keep
    from .values import XY

type Taken = tuple[int, int, int] | tuple[int, int, int, str]
"""A horizontal run already laid: its y, its x range and, for one that blocks other nets only, its net."""

type Legs = tuple[XY, XY]
"""A jog's top and bottom pin points: the feet of its two vertical legs."""

type Span = tuple[int, int, frozenset[str]] | tuple[int, int, frozenset[str], Legs, str]
"""A bend's x range and the symbols its wire belongs to, with the jog's pin points and net when its legs count."""


type Hard = tuple[Sequence[Keep], Mapping[str, Sequence[XY]], bool]
"""The hard keeps a bend row must not pass, the pin points of the bodies among them, and whether a row stays between its span's pins."""


def taken_rows(runs: Sequence[tuple[XY, XY]]) -> tuple[Taken, ...]:
    """The horizontal runs among these segments, as (y, x0, x1)."""
    return tuple((a[1], min(a[0], b[0]), max(a[0], b[0])) for a, b in runs if a[1] == b[1] and a != b)


def _free(y: int, span: Span, taken: Sequence[Taken], hard: Hard, grid: int) -> bool:
    """No taken run on the grid row over the span, and no keep it passes (`through_keeps`, the body rule of `body_hit`).

    A span that names its jog's pin points (`Legs`) also keeps the two vertical legs, pin to row, clear of the bodies.
    """
    match span:
        case (x0, x1, own, ends, net):
            pass
        case (x0, x1, own):
            ends, net = (), None
    keeps, pins, between = hard
    legs = (Box(x, min(y, py), 0, abs(py - y)) for x, py in ends)
    bodies = tuple(k for k in keeps if k.kind == KeepKind.BODY)
    return not any(t[0] // grid == y // grid and t[1] <= x1 and x0 <= t[2] and t[3:] != (net,) for t in taken) and not (
        (ends and between and not ends[0][1] < y < ends[1][1])  # a merged stair's rows run past one wire's pin levels (R7401)
        or room(Box(x0, y, x1 - x0, 0), keeps, own=Own(own, wire=(ends, pins)))
        or any(room(leg, bodies, own=Own(own, wire=(ends, pins))) for leg in legs)
    )


def _pick(free: Iterable[int], ys: Sequence[int], span: Span, keeps: Sequence[Keep]) -> int | None:
    """The first `free` row that meets no marker box of the jog's own symbols; else the first (LANE-JOG)."""
    x0, x1, own = span[:3]
    marks = [k for k in keeps if k.kind == KeepKind.MARKER and k.owner in own]
    first = None
    for r in free:
        if not room(Box(x0, ys[r], x1 - x0, 0), marks):
            return r
        first = r if first is None else first
    return first


def bend_rows(
    ys: Sequence[int],
    spans: Sequence[Sequence[Span]],
    taken: Sequence[Taken],
    hard: Hard,
    *,
    grid: int,
) -> list[list[int | None]]:
    """The row index of each span of each level (spans[k] are level k's x spans; ys the rows' y, top down).

    `_pick` takes a `_free` row at the level's depth or below, else None, a loss (R1225). A level's spans share a row;
    a span steps on only when the row is blocked, or to keep off a reference of its own net while another row is free.
    """
    rows: list[list[int | None]] = []
    last = -1
    for k, level in enumerate(spans):
        start = max(k, last + 1)
        rows.append([_pick((r for r in range(start, len(ys)) if _free(ys[r], s, taken, hard, grid)), ys, s, hard[0]) for s in level])
        last = max([last, *(r for r in rows[-1] if r is not None)])
    return rows
