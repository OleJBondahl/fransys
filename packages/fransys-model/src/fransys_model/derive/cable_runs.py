"""Cable blocks grouped into part runs: one run per part number, the blocks in their given order."""

from collections import defaultdict
lazy from collections.abc import Iterable

from .rows_cable_run import CableBlockRef, CableRun

__all__ = ["NO_PART", "cable_runs"]

NO_PART = "No part number"


def cable_runs(blocks: Iterable[CableBlockRef]) -> tuple[CableRun, ...]:
    """`blocks` grouped by part number, parts sorted by it, blocks in their given order.

    Blocks with no part number form the last run, headed `NO_PART`, or by their names when all have one.
    """
    groups: defaultdict[str, list[CableBlockRef]] = defaultdict(list)
    for block in blocks:
        groups[block.mpn].append(block)
    ordered = [*sorted(key for key in groups if key), *([""] if "" in groups else [])]
    return tuple(CableRun(heading=key or _partless_heading(groups[key]), blocks=tuple(groups[key])) for key in ordered)


def _partless_heading(blocks: list[CableBlockRef]) -> str:
    return ", ".join(b.name for b in blocks) if all(b.name for b in blocks) else NO_PART
