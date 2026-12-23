"""Symbols on no net and under no anchor: el leaves them off the page and says so (R336, R364)."""

from typing import TYPE_CHECKING

from fransys_model.derive import function_item, is_rail_terminal, terminal_items
from fransys_model.kernel import render_id

from .kit_keys import function_of
from .placement_skips import Skipped, in_order, unwired_reason, wired_elsewhere
from .symbol_kit import hidden_functions

if TYPE_CHECKING:
    from collections.abc import Sequence

    from fransys_layout.core import Anchor, Net, Sym

    from .placement_env import Env

__all__ = ["without_loose"]


def without_loose(env: Env, syms: Sequence[Sym], nets: Sequence[Net], anchors: Sequence[Anchor]) -> tuple[tuple[Sym, ...], tuple[Skipped, ...]]:
    """The symbols a net or anchor touches, and a `Skipped` per function whose symbol none does.

    A spare if its item keeps another or it is declared `unused=`; else FUNCTION_UNWIRED, none for a rail, earthed or hidden terminal (R911, R5158).
    A unit's boundary function is never loose (model-0426, R3956): its symbol is kept with its pins open, a rail terminal aside.
    """
    item = {f: function_item(env.model, function_of(env.model, f)) for f in env.owner}
    edge = {sid for f, sid in env.owner.items() if function_of(env.model, f) in env.boundary and not is_rail_terminal(env.model, item[f])}
    touched = {ref.sym for net in nets for ref in net.pins} | {a.pin.sym for a in anchors} | edge
    kept = tuple(s for s in syms if s.id in touched)
    gone = {s.id for s in syms} - touched
    quiet = {f for f, sid in env.owner.items() if sid in env.earthed_or_hidden and item[f] in terminal_items(env.model)}
    live = {item[f] for f, sid in env.owner.items() if sid in touched}
    lost = {
        Skipped("function", render_id(f), unwired_reason(env.model, function_of(env.model, f), kept_sibling=item[f] in live))
        for f, sid in env.owner.items()
        if sid in gone and f not in quiet and not is_rail_terminal(env.model, item[f]) and not wired_elsewhere(env.model, function_of(env.model, f))
    }
    for f in (f for f in hidden_functions(env.model) if not wired_elsewhere(env.model, f)):  # hidden: the model's finding (R5236)
        lost.add(Skipped("function", render_id(f), unwired_reason(env.model, f, kept_sibling=function_item(env.model, f) in live)))
    return kept, in_order(lost)
