"""Spans on one axis take levels on the other: the one routine of jogs, joins, markers and tiers."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence


def levels(spans: Sequence[tuple[int, int]], order: Sequence[int], nets: Sequence[str] = ()) -> tuple[int, ...]:
    """Level of each span: overlapping spans of two nets never share one; the earlier in `order` lies lower.

    `order` lists span indices, the one nearest the origin first. A span takes one level above the highest earlier span it
    overlaps (touching ends overlap: a shared corner draws a T); one of its net (`nets`) may share it, as two rows close a loop.
    """
    level = [0] * len(spans)
    for pos, i in enumerate(order):
        lo, hi = spans[i]
        earlier = (level[j] + (not nets or nets[j] != nets[i]) for j in order[:pos] if spans[j][0] <= hi and lo <= spans[j][1])
        level[i] = max(earlier, default=0)
    return tuple(level)


def stem_levels(spans: Sequence[tuple[int, int]], order: Sequence[int], stems: Sequence[int]) -> tuple[int, ...]:
    """Level of each span: overlapping spans never share one.

    A span whose stem lies in an earlier span, or holds its stem, lies above it; spans
    that overlap with neither stem in the other may share a level (R362).
    """
    level = [0] * len(spans)
    for pos, i in enumerate(order):
        lo, hi = spans[i]
        near = [j for j in order[:pos] if spans[j][0] <= hi and lo <= spans[j][1]]
        floor = max(
            (level[j] + 1 for j in near if spans[j][0] <= stems[i] <= spans[j][1] or lo <= stems[j] <= hi),
            default=0,
        )
        taken = {level[j] for j in near}
        level[i] = next(n for n in range(floor, floor + len(near) + 1) if n not in taken)
    return tuple(level)


def ranked_levels(spans: Sequence[tuple[int, int]], keys: Sequence[int]) -> tuple[int, ...]:
    """`stem_levels` taken along `keys`, ties by index: the one stagger order (R362, R576)."""
    order = sorted(range(len(spans)), key=lambda i: (keys[i], i))
    return stem_levels(spans, order, keys)
