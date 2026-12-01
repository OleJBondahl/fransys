"""The symbols standing in a row, the values a finding about the row carries.

The symbols come as each block's card first, then the cells of the row's columns.
The ids stay core ids; the layer that turns a finding into consumer text names each by its designation.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping

    from .flow_values import Block, Column
    from .values import PagePlan


def row_devices(plan: PagePlan, index: int, blocks: Mapping[str, Block], columns: Mapping[str, Column]) -> tuple[str, ...]:
    """The symbols standing in row `index`, once each: each block's card first, then the cells of the row's columns."""
    row = plan.rows[index]
    anchors = [a for b in row.blocks if (a := blocks[b].anchor)]
    cells = [cell.sym for c in row.columns for lane in columns[c].lanes for cell in lane.cells]
    return tuple(dict.fromkeys([*anchors, *cells]))
