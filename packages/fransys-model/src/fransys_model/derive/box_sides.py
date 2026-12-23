"""The sides a generic box's pins are pinned to: a part's `box_side`, else a stated line/load side, else the box's power.

One home for the rule (layout-0102, model-0344): the old engine and `fransys_el` both call it.
"""

from itertools import repeat
lazy from collections.abc import Sequence

from fransys_model.derive.facts.energy_flow import takes_energy
from fransys_model.derive.facts.item_of_port import item_of_port
from fransys_model.derive.indexes import build_indexes
from fransys_model.derive.kinds import only_connectors
from fransys_model.derive.placement_reads import function_ports
from fransys_model.derive.potential import port_potential_current, port_potential_rank
from fransys_model.derive.power import port_power_kind
from fransys_model.elecdef import Current, Side
from fransys_model.vocab.enums import PowerKind
from fransys_model.vocab.tables import function_templates, functions, port_templates
from fransys_model.vocab.tables import terminals as port_table
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab.core import Item, Terminal

__all__ = ["pinned_box_sides"]

_WORDS = {"top": "n", "bottom": "s"}  # the part's `box_side` words
_FLOW = {Side.A: "n", Side.B: "s"}  # a pin's stated side: line, load
_POTENTIALS = 2  # a box on this many declared potentials or more has them all on top


def _by_kind(dc: dict[Id[Terminal], PowerKind], *, shut: bool, bare: bool) -> dict[Id[Terminal], str]:
    """Supply N, ground or earth S (the symbol hangs below); all S when `shut`, all N if `bare`."""
    return {p: "n" if (k is PowerKind.SUPPLY or bare) and not shut else "s" for p, k in dc.items()}


def _stated_side(model: Model, port: Id[Terminal]) -> str | None:
    """The side the part's `box_side` gives `port` through its function's template, else `None`."""
    template = functions(model)[port_table(model)[port].function].template
    return None if template is None else _WORDS.get(function_templates(model)[template].box_side or "")


def _port_side(model: Model, port: Id[Terminal]) -> Side | None:
    """The line or load side the part states for `port`."""
    template = port_table(model)[port].template
    return None if template is None else port_templates(model)[template].side


def _flows(model: Model, item: Id[Item]) -> bool:
    """Whether `item` states a line and a load pin across its functions that take no energy."""
    free = [f for f in build_indexes(model).functions_by_item.get(item, ()) if not takes_energy(model, f)]
    return {Side.A, Side.B} <= {_port_side(model, p) for f in free for p in function_ports(model, f)}


def _flow_sides(model: Model, ports: Sequence[Id[Terminal]]) -> dict[Id[Terminal], str]:
    """Line N, load S, for each pin that states a side on a function that takes no energy, in a box that states both."""
    own = {p: functions(model)[port_table(model)[p].function] for p in ports}
    flowing = {i for i in {f.item for f in own.values()} if _flows(model, i)}
    sided = {p: _port_side(model, p) for p, f in own.items() if f.item in flowing and not takes_energy(model, f.id)}
    return {p: _FLOW[side] for p, side in sided.items() if side is not None}


def pinned_box_sides(model: Model, ports: Sequence[Id[Terminal]], *, stated_only: bool = False) -> dict[Id[Terminal], str | None]:
    """The side ("n" or "s") a part or the power of a box decides for each of its `ports`, else `None`.

    A pin whose function's part states `box_side` has that side (top N, bottom S), whatever else is true.
    Otherwise, in a box that states a line and a load pin among its functions that take no energy (a
    pass-through module), a line pin of such a function is N and a load pin S, whatever else the box holds.
    Otherwise a box with a pin on a supply, ground or earth net, drawn as a symbol: a supply pin N and the
    rest of those S, but when it has an AC pin too (a port on no such net that carries AC), every
    AC pin N and all those S. A box whose pins are all on such nets has every pin N
    (REFERENCE-PAIR: a straight riser for the return). Without such a pin, a box on two or more
    declared potentials has every pin that carries one on N, so a supply whose + and - are
    wired stands both on N.
    A box whose every function is a connector has every pin on N, as a box of power pins only does.
    Ports neither decides are `None`; with `stated_only`, the power decides none and only what the part states does.
    """
    sides: dict[Id[Terminal], str | None] = dict(zip(ports, repeat(None), strict=False)) if stated_only else _power_sides(model, ports)
    if not stated_only:
        sides.update(_connector_sides(model, ports))
    sides.update(_flow_sides(model, ports))
    sides.update({p: s for p in ports if (s := _stated_side(model, p)) is not None})
    return sides


def _connector_sides(model: Model, ports: Sequence[Id[Terminal]]) -> dict[Id[Terminal], str]:
    """Every pin of a box whose every function is a connector, on N."""
    return {p: "n" for p in ports if only_connectors(model, item_of_port(model, p))}


def _power_sides(model: Model, ports: Sequence[Id[Terminal]]) -> dict[Id[Terminal], str | None]:
    """The sides the power of the box decides (the rule `pinned_box_sides` gives)."""
    sides: dict[Id[Terminal], str | None] = dict(zip(ports, repeat(None), strict=False))
    kinds = {p: port_power_kind(model, p) for p in ports}
    dc = {p: kind for p, kind in kinds.items() if kind is not PowerKind.NONE}
    if dc:
        ac = [p for p in ports if p not in dc and port_potential_current(model, p) is Current.AC]
        sides.update(_by_kind(dc, shut=bool(ac), bare=len(dc) == len(ports)))
        sides.update(dict.fromkeys(ac, "n"))
        return sides
    ranked = {p: r for p in ports if (r := port_potential_rank(model, p)) is not None}
    if len(set(ranked.values())) >= _POTENTIALS:
        sides.update(dict.fromkeys(ranked, "n"))
    return sides
