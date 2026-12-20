"""The one allotter of a reference's id: its position in the plan, so `Marker.ref` tells the ends of one Ref from another's (R5264)."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable

    from .values import Ref


def allotted(refs: Iterable[Ref], first: int = 0) -> tuple[Ref, ...]:
    """`refs` with ids `first`, `first + 1`, ... in their order: the same plan gives the same ids."""
    return tuple(replace(r, id=first + i) for i, r in enumerate(refs))
