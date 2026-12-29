"""`build`: the one function that turns a model into a `PlacementProblem` (el-0002)."""

from typing import TYPE_CHECKING

from fransys_layout.core import PlacementProblem
from fransys_model.kernel import render_id

from .placement_anchors import anchors_of
from .placement_annexes import label_annexes, wider_annexes
from .placement_env import make_env
from .placement_facts import facts_of
from .placement_hints import hints_of
from .placement_loose import without_loose
from .placement_nets import nets_of
from .placement_skips import Skipped, in_order
from .placement_syms import strip_tags, syms_of

if TYPE_CHECKING:
    from electrical_symbols import Library
    from fransys_model.kernel import Model

    from .placement_kit import SymbolKit
    from .placement_options import Conventions

__all__ = ["build"]


def build(model: Model, kit: SymbolKit, conventions: Conventions, library: Library) -> tuple[PlacementProblem, tuple[Skipped, ...]]:
    """The placement problem of `model` (symbols, nets, facts, hints) and what it left out.

    The `Skipped` omissions (a net under two drawn pins, a function with no symbol in a keep-whole set) become findings in P6.1.
    Raises `ProblemError` for a function with no pick, a hint naming a group nothing is drawn in, or a pin the kit does not name.
    """
    env = make_env(model, kit, conventions, library)
    syms = syms_of(env)
    nets, net_skips = nets_of(env, syms)
    anchors = anchors_of(model, kit, library, conventions.text_height)
    syms, loose_skips = without_loose(env, syms, nets, anchors)
    facts, function_skips = facts_of(env, syms)
    tags = strip_tags(env)
    annexes = label_annexes(syms, conventions.options, "", tags)
    spare = {Skipped("function", render_id(k), why) for k, why in env.spare.items()}
    hints = hints_of(env, syms)
    wider = wider_annexes(syms, conventions.options, "", tags)
    problem = PlacementProblem(conventions.area, syms, nets, facts, hints, anchors, annexes, wider)
    return problem, in_order({*net_skips, *function_skips, *loose_skips, *spare})
