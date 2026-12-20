"""The bend row of each level of a jog nest, kept off the rows the page already holds (R428)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .clearance import KeepKind, Own, room
from .values import Box

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from .clearance import Keep
    from .values import XY

type Taken = tuple[int, int, int]
"""A horizontal run already laid: its y and its x range."""

type Legs = tuple[XY, XY]
"""A jog's top and bottom pin points: the feet of its two vertical legs."""

type Span = tuple[int, int, frozenset[str]] | tuple[int, int, frozenset[str], Legs]
"""A bend's x range and the symbols its wire belongs to, with the jog's pin points when its legs count."""


type Hard = tuple[Sequence[Keep], Mapping[str, Sequence[XY]]]
"""The hard keeps a bend row must not pass, and the pin points of the bodies among them."""


def taken_rows(runs: Sequence[tuple[XY, XY]]) -> tuple[Taken, ...]:
    """The horizontal runs among these segments, as (y, x0, x1)."""
    return tuple((a[1], min(a[0], b[0]), max(a[0], b[0])) for a, b in runs if a[1] == b[1] and a != b)


def _free(y: int, span: Span, taken: Sequence[Taken], hard: Hard, grid: int) -> bool:
    """No taken run on the grid row over the span, and no keep it passes (`through_keeps`, the body rule of `body_hit`).

    A span that names its jog's pin points (`Legs`) also keeps the two vertical legs, pin to row, clear of the bodies.
    """
    match span:
        case (x0, x1, own, ends):
            pass
        case (x0, x1, own):
            ends = ()
    keeps, pins = hard
    legs = (Box(x, min(y, py), 0, abs(py - y)) for x, py in ends)
    bodies = tuple(k for k in keeps if k.kind == KeepKind.BODY)
    return not any(t[0] // grid == y // grid and t[1] <= x1 and x0 <= t[2] for t in taken) and not (
        room(Box(x0, y, x1 - x0, 0), keeps, own=Own(own, wire=(ends, pins)))
        or any(room(leg, bodies, own=Own(own, wire=(ends, pins))) for leg in legs)
    )


def bend_rows(
    ys: Sequence[int],
    spans: Sequence[Sequence[Span]],
    taken: Sequence[Taken],
    hard: Hard,
    *,
    grid: int,
) -> list[int | None]:
    """The row index of each level (spans[k] are level k's x spans; ys the rows' y, top down).

    A level takes the first row at or beyond its depth, below the one before it, that `_free` frees over its spans;
    with none free it has no row, None: a loss (R1225).
    """
    room = len(ys)
    rows: list[int | None] = []
    last = -1
    for k, level in enumerate(spans):
        r = max(k, last + 1)
        while r < room and not all(_free(ys[r], s, taken, hard, grid) for s in level):
            r += 1
        rows.append(r if r < room else None)
        last = r if r < room else last
    return rows
