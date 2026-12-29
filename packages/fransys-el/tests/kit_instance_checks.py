"""What the kit must hold for any model it draws: a generic box for every connector, one pick per channel and pole group (el-0014)."""

from typing import TYPE_CHECKING

from conventions_fixtures import house
from fransys_el import build_fitted, lay_out_drawn, symbol_kit
from fransys_el.symbol_kit import drawn_functions

from electrical_symbols import GENERIC_BOX_KEY, LIBRARY
from fransys_model.derive import (
    function_role,
    pole_gangs,
    schematic_functions,
)
from fransys_model.vocab import FunctionKind, functions

if TYPE_CHECKING:
    from fransys_el.placement_kit import SymbolKit

    from fransys_model.kernel import Model

__all__ = ["built", "check_channels", "check_connectors", "check_gangs", "laid_out"]


def built(model: Model) -> SymbolKit:
    """The kit of `model`, after `fransys_el.build` took it: no `ProblemError`."""
    kit = symbol_kit(model, LIBRARY)
    build_fitted(model, kit, house(), LIBRARY)
    return kit


def check_connectors(model: Model, kit: SymbolKit) -> int:
    """Every connector function is a generic-box pick or a member of one; returns the connector count."""
    held = {m for pick in kit.values() for m in pick.members}
    connectors = [f for f in drawn_functions(model) if function_role(model, f).pin_group]
    assert all(f in held or kit[f].key == GENERIC_BOX_KEY for f in connectors)
    return len(connectors)


def check_channels(model: Model, kit: SymbolKit) -> int:
    """Every PLC channel is a pick or a member of one; returns the channel count."""
    held = {m for pick in kit.values() for m in pick.members}
    channels = [f for f in schematic_functions(model) if functions(model)[f].kind is FunctionKind.PLC_CHANNEL]
    assert {f for f in channels if f in kit or f in held} == set(channels)
    return len(channels)


def check_gangs(model: Model, kit: SymbolKit) -> int:
    """Each pole gang's lead holds the other members; returns the gang count."""
    gangs = pole_gangs(model, frozenset(schematic_functions(model)))
    for gang in gangs:
        assert kit[gang.lead].members == gang.members[1:]
    return len(gangs)


def laid_out(model: Model, kit: SymbolKit) -> int:
    """`lay_out_drawn` writes the instance's layout: every scope and table read takes a box's key."""
    conventions = house()
    kit, (problem, _), sets = build_fitted(model, kit, conventions, LIBRARY)
    laid, *_ = lay_out_drawn(model, kit, sets, conventions, LIBRARY)
    assert laid is not model
    return len(problem.symbols)
