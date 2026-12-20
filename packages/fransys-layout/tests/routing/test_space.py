"""`routing.space`: D2's edge predicates (layout-0083).

Every value is made by hand: one box, `_BOX`, at x 16..40, y 16..32 on the grid of 8, and
cells and runs beside it. Each test states its own UNDO, the one-line change to
"""

import pytest

from fransys_layout.core.values import Box
from fransys_layout.routing.space import Run, crosses, obstacle_index, runs_along, step_admitted

_BOX = Box(x=16, y=16, w=24, h=16)
type _Cell = tuple[int, int]


def _admitted(first: _Cell, second: _Cell, ends: frozenset[_Cell] = frozenset()) -> bool:
    """P1 for a step past `_BOX`, asserting that the step read in the other direction agrees."""
    index = obstacle_index((_BOX,))
    forward = step_admitted(first, second, index, ends)
    assert step_admitted(second, first, index, ends) is forward
    return forward


@pytest.mark.parametrize(
    ("first", "second", "expected"),
    [
        ((24, 20), (24, 28), False),
        ((8, 20), (8, 28), True),
        ((20, 24), (28, 24), False),
        ((20, 40), (28, 40), True),
    ],
)
def test_a_step_through_the_interior_is_refused_and_its_clear_twin_admitted(first: _Cell, second: _Cell, *, expected: bool) -> None:
    """A step inside the box is refused; the same step clear of it is admitted.

    # UNDO: negate the `not` of the x-band test in `_touches`' vertical branch
    """
    assert _admitted(first, second) is expected


@pytest.mark.parametrize(
    ("ends", "expected"),
    [
        (frozenset({(16, 16)}), True),
        (frozenset(), False),
        (frozenset({(16, 8)}), False),
        (frozenset({(28, 16)}), False),
    ],
)
def test_a_step_touching_the_box_only_at_its_own_end_cell_is_admitted(ends: frozenset[_Cell], *, expected: bool) -> None:
    """The step (16, 8) to (16, 16) meets a corner at its end; that end is open only in `ends`.

    # UNDO: `step_admitted` passes `frozenset()` to `_touches` instead of `ends`
    """
    assert _admitted((16, 8), (16, 16), ends) is expected


@pytest.mark.parametrize(
    ("run", "expected"),
    [
        (Run(x=28, y=8, to_x=28, to_y=40), True),
        (Run(x=8, y=8, to_x=8, to_y=40), False),
        (Run(x=8, y=24, to_x=48, to_y=24), True),
        (Run(x=8, y=40, to_x=48, to_y=40), False),
        (Run(x=20, y=20, to_x=20, to_y=28), True),
        (Run(x=20, y=20, to_x=36, to_y=20), True),
        (Run(x=24, y=24, to_x=24, to_y=40), True),
    ],
)
def test_a_run_through_or_inside_the_box_crosses_and_one_clear_of_it_does_not(run: Run, *, expected: bool) -> None:
    """Through the interior, on either axis, or wholly inside, is a crossing; clear is not.

    # UNDO: in `crosses`, `box.x < run.to_x` becomes `box.x > run.to_x`
    """
    assert crosses(_BOX, run) is expected


@pytest.mark.parametrize(
    ("run", "expected"),
    [
        (Run(x=16, y=8, to_x=16, to_y=40), True),
        (Run(x=16, y=32, to_x=16, to_y=40), False),
        (Run(x=16, y=8, to_x=16, to_y=16), False),
        (Run(x=8, y=32, to_x=48, to_y=32), True),
        (Run(x=8, y=24, to_x=48, to_y=24), False),
        (Run(x=8, y=8, to_x=48, to_y=8), False),
    ],
)
def test_a_run_lies_along_a_box_only_on_a_side_for_a_positive_length(run: Run, *, expected: bool) -> None:
    """A side shared for a positive length counts; a touch at a corner or a crossing does not.

    # UNDO: in `runs_along`, `min(run.to_y, bottom) > max(run.y, box.y)` becomes `>=`
    """
    assert runs_along(_BOX, run) is expected


@pytest.mark.parametrize(
    ("run", "along"),
    [
        (Run(x=40, y=8, to_x=40, to_y=24), True),  # the right side, from above into it
        (Run(x=16, y=32, to_x=24, to_y=32), True),  # the bottom side
        (Run(x=40, y=0, to_x=40, to_y=16), False),  # meets the corner only
        (Run(x=8, y=24, to_x=48, to_y=24), False),  # crosses both sides
        (Run(x=48, y=16, to_x=48, to_y=32), False),  # beside the box, off its side
    ],
)
def test_runs_along_is_a_side_shared_for_a_length_and_never_a_crossing(run: Run, *, along: bool) -> None:
    """BO6-SHRINK. UNDO: `runs_along`: `> max(run.y, box.y)` -> `>= max(run.y, box.y)`."""
    assert runs_along(_BOX, run) is along
