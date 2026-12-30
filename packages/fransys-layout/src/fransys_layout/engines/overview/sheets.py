"""The diagram frame's sheets: columns placed left to right, a new sheet when needed.

A sheet ends after column `c` when column `c + 1` plus its trailing room would pass the right pad.
The next sheet starts at the cut's leading zone. A column that fits no sheet alone cannot be placed.
"""

lazy from collections.abc import Sequence

lazy from fransys_layout.engines.overview.lanes.diagram_channels import Pair
lazy from fransys_layout.engines.overview.place_frames import Sides
lazy from fransys_layout.engines.overview.sheet_values import DiagramFacts


def _next_x(sheet: Sequence[tuple[int, int]], widths: Sequence[int], pairs: Sequence[Pair]) -> int:
    """Where the column after the sheet's last one would start, in the channel's width."""
    last, x = sheet[-1]
    return x + widths[last] + pairs[last].width


def split_sheets(
    widths: Sequence[int], pairs: Sequence[Pair], facts: DiagramFacts, starts: frozenset[int], sides: Sides
) -> tuple[tuple[tuple[int, int], ...], ...] | None:
    """Each sheet's columns as (column index, x), or None when a column fits no sheet alone."""
    limit = facts.width - facts.page_pad
    sheets: list[list[tuple[int, int]]] = [[]]
    for c, width in enumerate(widths):
        x = _next_x(sheets[-1], widths, pairs) if sheets[-1] else facts.page_pad + sides.opens[c] + sides.held_l[c]
        trail = pairs[c].trail + sides.held_r[c]
        if sheets[-1] and (c in starts or x + width + trail > limit):
            sheets.append([])
            x = pairs[c - 1].lead + sides.held_l[c]
        if x + width + trail > limit:
            return None
        sheets[-1].append((c, x))
    return tuple(tuple(s) for s in sheets)
