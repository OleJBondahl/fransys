"""A generic box whose row passes the page is drawn as parts, the fewest equal ones that fit (WIDE-BOX-PARTS)."""

from typing import TYPE_CHECKING

from electrical_symbols import is_generic_box
from fransys_layout.core import overfull_boxes

from .lay_out_core import set_problems
from .placement_ids import symbol_ids
from .placement_problem import build
from .symbol_boxes import split_boxes

if TYPE_CHECKING:
    from electrical_symbols import Library
    from fransys_layout.core import PlacementProblem
    from fransys_model.kernel import Model

    from .lay_out_core import SetProblem
    from .placement_kit import PickKey, SymbolKit
    from .placement_options import Conventions
    from .placement_skips import Skipped

__all__ = ["build_fitted"]


def _over(
    model: Model, kit: SymbolKit, problem: PlacementProblem, conventions: Conventions, library: Library
) -> tuple[set[PickKey], tuple[SetProblem, ...]]:
    """The box keys whose card passes the page in a set that draws them, and those sets."""
    sets = tuple(set_problems(model, kit, problem, (conventions, library)))
    over = frozenset().union(*(overfull_boxes(cuts.problem, sized) for _, cuts, sized in sets))
    return {k for k, sid in symbol_ids(model, kit).items() if sid in over and is_generic_box(kit[k].key)}, sets


def build_fitted(
    model: Model, kit: SymbolKit, conventions: Conventions, library: Library
) -> tuple[SymbolKit, tuple[PlacementProblem, tuple[Skipped, ...]], tuple[SetProblem, ...]]:
    """`kit` with each overfull box in the fewest equal parts that fit, its built problem and the sets `lay_out_drawn` solves."""
    parts: dict[PickKey, int] = {}
    now, home = kit, {k: k for k in kit}
    while True:
        built = build(model, now, conventions, library)
        over, sets = _over(model, now, built[0], conventions, library)
        wide = {home[k] for k in over}
        grow = {k for k in wide if parts.get(k, 1) < len(kit[k].ports)}
        if not grow:
            return now, built, sets
        parts |= {k: parts.get(k, 1) + 1 for k in grow}
        now, home = split_boxes(model, kit, {k: -(-len(kit[k].ports) // n) for k, n in parts.items()})
