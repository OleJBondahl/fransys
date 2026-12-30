"""The ERRORs for order hints in a cycle (R468) and for a group-naming hint whose group draws nothing (R1841, SHEET-HINT)."""

from graphlib import CycleError, TopologicalSorter

from fransys_model.derive.drawn_groups import group_draws, group_members_drawn_in
from fransys_model.derive.order import order_hint_key
from fransys_model.derive.placement_reads import node_label
from fransys_model.layout import GroupSheet, ItemOrder, OrderHint, layout_of
from fransys_model.vocab.codes import (
    ORDER_GROUP_DRAWS_NOTHING,
    ORDER_HINT_CYCLE,
    SHEET_GROUP_DRAWS_NOTHING,
    finding,
)
lazy from fransys_model.kernel import Finding, Id, Model
lazy from fransys_model.vocab import AspectNode

__all__ = ["check_order_hint_cycle", "check_order_hint_draws_nothing"]


def check_order_hint_cycle(model: Model) -> tuple[Finding, ...]:
    """One ERROR naming the Origin of each hint in a cycle of `fr.layout.order` hints, else none."""
    hints = (*layout_of(model, OrderHint).values(), *layout_of(model, ItemOrder).values())
    ends = {h.id: (h.before, h.after) if type(h) is ItemOrder else ((h.before,), (h.after,)) for h in hints}
    graph: dict[object, set[object]] = {}
    for before, after in ends.values():
        for end in after:
            graph.setdefault(end, set()).update(before)
    try:
        TopologicalSorter(graph).prepare()
    except CycleError as error:
        loop = set(error.args[1])
    else:
        return ()
    ring = sorted((h for h in hints if all(loop.intersection(e) for e in ends[h.id])), key=order_hint_key)
    places = ", ".join(f"{model.origins[h.id].file}:{model.origins[h.id].line}" for h in ring)
    return (
        finding(
            ORDER_HINT_CYCLE,
            tuple(h.id for h in ring),
            f"order hints contradict each other in a cycle ({places})",
        ),
    )


def _draws_nothing_text(model: Model, group: Id[AspectNode], hint: str, fix: str, drop: str) -> str:
    """The message for a `hint` naming `group`, which draws no function: where its members are drawn, and the fix."""
    name = f"={node_label(model, group)}"
    elsewhere = ", ".join(f"={node_label(model, g)}" for g in group_members_drawn_in(model, group))
    where = f"its members are drawn in {elsewhere}" if elsewhere else "it has no member to draw"
    return f"{hint} names group {name}, which draws nothing ({where}); {fix} the group they are drawn in, or drop the {drop}"


def check_order_hint_draws_nothing(model: Model) -> tuple[Finding, ...]:
    """One ERROR per group named by an `OrderHint` end or a `GroupSheet` in which no function is drawn, in any set."""
    orders = sorted(layout_of(model, OrderHint).values(), key=order_hint_key)
    sheets = sorted(layout_of(model, GroupSheet).values(), key=order_hint_key)
    return (
        *(
            finding(ORDER_GROUP_DRAWS_NOTHING, (hint.id,), _draws_nothing_text(model, end, "order hint", "order", "hint"))
            for hint in orders
            for end in (hint.before, hint.after)
            if not group_draws(model, end)
        ),
        *(
            finding(SHEET_GROUP_DRAWS_NOTHING, (hint.id,), _draws_nothing_text(model, group, "sheet", "sheet", "call"))
            for hint in sheets
            for group in hint.groups
            if not group_draws(model, group)
        ),
    )
