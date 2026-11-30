"""The pair step: the y a pair of consecutive cells needs for the flags on the wire between them.

A flag box reaches along the wire from its pin; the step between two cells keeps both.
"""

from __future__ import annotations

from itertools import pairwise
from typing import TYPE_CHECKING

from .row_extent import grid_up

if TYPE_CHECKING:
    from .flow_values import Cell
    from .place_env import PageEnv
    from .place_room import Step


def _reach(env: PageEnv, cell: Cell, pin: str | None, *, below: bool) -> int:
    """The G the tallest flag hung at `pin` of `cell` reaches along the wire, below it or above it (its measured box)."""
    face = "S" if below else "N"
    boxes = [h.box_rel for h in env.hangings.get((cell.sym, pin or "", cell.orient), ()) if h.kind != "anchor" and h.side == face]
    return max((b.y + b.h if below else -b.y for b in boxes), default=0)


def pair_steps(env: PageEnv) -> dict[Step, int]:
    """The pin-to-pin y step each pair of consecutive cells needs for the flags between them.

    The flags of the upper cell's bottom pin and the lower cell's top pin stand on the wire
    between them. The fold holds a lane end's flags in its footprint, so only a pair has a step.
    """
    out: dict[Step, int] = {}
    for pc in env.pcs.values():
        for li, cells in enumerate(pc.lanes):
            for i, (a, b) in enumerate(pairwise(cells)):
                need = _reach(env, a, a.bottom_pin, below=True) + _reach(env, b, b.top_pin, below=False)
                if need:
                    out[pc.id, li, i] = grid_up(need, env.options.wiring_grid)
    return out
