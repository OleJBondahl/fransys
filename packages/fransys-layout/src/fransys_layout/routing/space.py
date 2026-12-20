"""One page model of space (layout-0083): the three edge predicates over a page's shapes."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from fransys_layout.geometry import Direction, Point, meets
lazy from fransys_layout.core.values import Box

from .cell_index import CellIndex

if TYPE_CHECKING:
    from collections.abc import Iterable


# A wiring-grid point as a plain pair, so the search can key dicts and sets with it.
type Cell = tuple[int, int]


@dataclass(frozen=True, slots=True)
class End:
    """One end of an edge: the port's page position and the way it points."""

    at: Point
    facing: Direction


@dataclass(frozen=True, slots=True)
class Run:
    """An axis-aligned segment, ends ordered: `x <= to_x`, `y <= to_y`; zero length is a point."""

    x: int
    y: int
    to_x: int
    to_y: int


def run_of(first: Point, second: Point) -> Run:
    """The run between two points that share exactly one coordinate."""
    return Run(
        x=min(first.x, second.x),
        y=min(first.y, second.y),
        to_x=max(first.x, second.x),
        to_y=max(first.y, second.y),
    )


def obstacle_index(obstacles: Iterable[Box]) -> CellIndex[Box]:
    """The obstacle boxes keyed by the wiring-grid cells they meet, for `step_admitted`."""
    return CellIndex((one, one) for one in obstacles)


def step_admitted(first: Cell, second: Cell, obstacles: CellIndex[Box], ends: frozenset[Cell]) -> bool:
    """A route step admitted closed: no obstacle box touches it, but at an end cell."""
    return not any(_touches(box, first, second, ends) for box in obstacles.meeting(first[0], first[1], second[0], second[1]))


def crosses(box: Box, run: Run) -> bool:
    """An interior crossing: `run` passes through the interior of `box`, both axes strict."""
    return meets((run.x, run.to_x), (box.x, box.x + box.w), closed=False) and meets((run.y, run.to_y), (box.y, box.y + box.h), closed=False)


def runs_along(box: Box, run: Run) -> bool:
    """Whether `run` lies on a side of `box` for a positive length; a crossing does not."""
    right, bottom = box.x + box.w, box.y + box.h
    if run.x == run.to_x and run.x in (box.x, right):
        return min(run.to_y, bottom) > max(run.y, box.y)
    if run.y == run.to_y and run.y in (box.y, bottom):
        return min(run.to_x, right) > max(run.x, box.x)
    return False


def _touches(box: Box, first: Cell, second: Cell, ends: frozenset[Cell]) -> bool:
    """Whether the closed `box` meets the step, with an end that is an endpoint left out."""
    open_ends = (first in ends, second in ends)
    if first[0] == second[0]:
        if not box.x <= first[0] <= box.x + box.w:
            return False
        return _meets((first[1], second[1]), open_ends, box.y, box.y + box.h)
    if not box.y <= first[1] <= box.y + box.h:
        return False
    return _meets((first[0], second[0]), open_ends, box.x, box.x + box.w)


def _meets(reach: tuple[int, int], open_ends: tuple[bool, bool], low: int, high: int) -> bool:
    """Whether the step's `reach` meets `[low, high]`; an endpoint cell end is left out."""
    (one, other), (one_open, other_open) = reach, open_ends
    if one > other:
        one, other, one_open, other_open = other, one, other_open, one_open
    return meets((one, other), (low, high), open_a=(one_open, other_open))
