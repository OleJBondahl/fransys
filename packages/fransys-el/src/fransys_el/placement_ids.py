"""How symbols and pins are spelled (el-0002 S1, amended by el-0006): a symbol is `symbol_key`.

A core id is the function's order text, then its Id text. A pin is a
`PinRef(symbol, symbol port name)`.
"""

from collections import defaultdict
from typing import TYPE_CHECKING, cast

from electrical_symbols import is_generic_box
from fransys_layout.core import PinRef
from fransys_model.derive import (
    junction_at,
    port_name,
)
from fransys_model.derive.order import function_order_text, functions_in_order
from fransys_model.kernel import render_id

from .kit_keys import PickKey, box_ports, function_of, held_ports, is_known
from .placement_kit import Pick, SymbolKit, refuse

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable

    from fransys_model.kernel import Id, Model
    from fransys_model.vocab import Terminal

__all__ = ["net_key", "net_lead", "pin_names", "pin_ports", "symbol_ids", "symbol_key", "symbol_of"]


def symbol_key(model: Model, key: PickKey) -> str:
    """`"<function order text> [<port name>] <Id text>"`: the core breaks ties by `natural_key` of this text.

    The order text (`derive.order.function_order_text`) orders the symbols; the Id text only keeps the key unique.
    A PLC module's box takes its place from `Sym.rank` (`derive.order.plc_module_ranks`), not from this.
    """
    function = function_of(model, key)
    port = "" if function == key else f" {port_name(model, cast('Id[Terminal]', key))}"
    return f"{function_order_text(model, function)}{port} {render_id(key)}"


def net_lead(model: Model, ports: Iterable[Id[Terminal]]) -> Id[Terminal]:
    """The port that names a net: the least by function order text, then port name, never by Id (R1615); a junction's terminal is its pin."""
    return cast("Id[Terminal]", functions_in_order(model, dict.fromkeys(junction_at(model, p) for p in ports))[0])


def net_key(model: Model, ports: Iterable[Id[Terminal]]) -> str:
    """A net's core id, spelled as its lead port's `symbol_key`: the one spelling of a net, a bundle and a drawn wire's net."""
    return symbol_key(model, net_lead(model, ports))


def symbol_ids(model: Model, kit: SymbolKit) -> frozendict[PickKey, str]:
    """Each picked function's symbol id: the record Id's text, unique by construction (S1)."""
    for function in kit:
        if not is_known(model, function):
            refuse(
                f"kit key {function}",
                "the kit names a function or port not in the model",
                render_id(function),
            )
    return frozendict({function: symbol_key(model, function) for function in functions_in_order(model, kit)})


def symbol_of(kit: SymbolKit, ids: frozendict[PickKey, str]) -> frozendict[PickKey, str]:
    """The symbol id that draws each function: a lead its own, a member its lead's."""
    found = {}
    for lead, pick in kit.items():
        found[lead] = ids[lead]
        found.update(dict.fromkeys(pick.members, ids[lead]))
    return frozendict(found)


def _check(model: Model, lead: PickKey, pick: Pick, text: str, named: Collection[Id[Terminal]]) -> None:
    """Every port of the lead and its members is in `named`, the ports of every pick, and the pick names no other function's port."""
    boxed = is_generic_box(pick.key)
    keys = (function_of(model, lead) if boxed else lead, *pick.members)
    if pick.part_of:  # a function may span parts: a part draws ports of one it does not own
        keys = tuple(dict.fromkeys((*keys, *(function_of(model, p) for p in pick.ports))))
    own = {p for f in keys for p in (box_ports(model, f, *keys) if boxed else held_ports(model, f))}
    missing = own - set(named)
    if missing:
        refuse(
            f"function {text}, port {port_name(model, min(missing))!r}",
            f"name the port in the Pick.ports of symbol {pick.key!r}",
            text,
        )
    stray = set(pick.ports) - own
    if stray:
        refuse(
            f"function {text}, pick {pick.key!r}",
            f"remove the {len(stray)} port(s) the function does not have from Pick.ports",
            text,
        )


def pin_names(model: Model, kit: SymbolKit, ids: frozendict[PickKey, str]) -> frozendict[Id[Terminal], PinRef]:
    """Each port of a drawn function as the `PinRef` of its symbol and symbol port."""
    found = {}
    named = {p for pick in kit.values() for p in pick.ports}
    for lead in functions_in_order(model, kit):
        pick = kit[lead]
        _check(model, lead, pick, ids[lead], named)
        found.update({port: PinRef(ids[lead], name) for port, name in pick.ports.items()})
    return frozendict(found)


def pin_ports(model: Model, kit: SymbolKit) -> dict[PinRef, list[Id[Terminal]]]:
    """Every model port that each symbol pin draws."""
    found: dict[PinRef, list[Id[Terminal]]] = defaultdict(list)
    for port, pin in pin_names(model, kit, symbol_ids(model, kit)).items():
        found[pin].append(port)
    return found
