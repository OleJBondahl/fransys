"""The key of a kit pick: a function, or a connector pin keyed by its port (el-0014).

A function is drawn as one symbol; a connector draws one symbol per pin view, and the old engine
named that view by the port. Every other module reads the key through these functions.
"""

from typing import TYPE_CHECKING, cast

from electrical_symbols import is_generic_box
from fransys_model.derive import (
    connected_ports,
    export_form_of,
    external,
    function_is_unused,
    function_item,
    function_ports,
    function_role,
    function_scopes,
    has_function,
    is_pe_pin,
    live_boundary_functions,
    port_function,
    port_is_unused,
    port_joins,
    same_pin_in,
    schematic_functions,
    scope_context,
    unconnected_ports,
)
from fransys_model.kernel import DIGEST_CACHE_SIZE, digest_cached
from fransys_model.layout import profile_of

from .placement_kit import Pick, PickKey, refuse

if TYPE_CHECKING:
    from collections.abc import Mapping

    from fransys_model.kernel import Id, Model
    from fransys_model.vocab import Function, Terminal

__all__ = ["PickKey", "box_ports", "function_of", "held_ports", "hidden_box_ports", "hides_unused_pins", "is_known", "pick_functions"]


def _function(model: Model, key: PickKey) -> Id[Function] | None:
    """The key as a function when the model has it; a key that is none is a pin's port."""
    as_function = cast("Id[Function]", key)
    return as_function if has_function(model, as_function) else None


def function_of(model: Model, key: PickKey) -> Id[Function]:
    """The function a key draws: itself, or the function of a pin's port."""
    found = _function(model, key) or port_function(model, cast("Id[Terminal]", key))
    if found is None:
        refuse(f"the model has no function or port {key}", "pick only keys the model has", str(key))
    return found


def pick_functions(model: Model, key: PickKey, pick: Pick) -> tuple[Id[Function], ...]:
    """Every function the symbol of `pick`, keyed `key`, draws a pin of: a box or a pole group several, a split part also its ports'."""
    ports = pick.ports if pick.part_of else ()
    return tuple(dict.fromkeys((function_of(model, key), *pick.members, *(function_of(model, p) for p in ports))))


def held_ports(model: Model, key: PickKey) -> tuple[Id[Terminal], ...]:
    """The model ports a key's symbol draws: a function's, or the one port of a pin."""
    function = _function(model, key)
    return (cast("Id[Terminal]", key),) if function is None else function_ports(model, function)


def hides_unused_pins(model: Model, function: Id[Function]) -> bool:
    """Whether the function's item is by others, or the profile of its first scope hides unused pins."""
    if external(model, function_item(model, function)):
        return True
    return profile_of(model, scope_context(function_scopes(model, function)[0])).hide_unused_pins


@digest_cached(DIGEST_CACHE_SIZE)
def _yields_to(model: Model) -> tuple[frozenset[Id[Terminal]], frozenset[Id[Terminal]]]:
    """The wired, and the wired or free, ports of the drawn functions: a pin yields its cell to one of these only (R6661)."""
    drawn = frozenset(p for f in schematic_functions(model) for p in function_ports(model, f))
    return drawn & connected_ports(model), drawn & {*connected_ports(model), *unconnected_ports(model)}


def box_ports(model: Model, key: PickKey) -> tuple[Id[Terminal], ...]:
    """The ports a generic box draws for a function key: all, but the unused ones where they are hidden (`hides_unused_pins`).

    A boundary function with every port spare keeps them (layout-0139, per function).
    With `[export] hide_pe` a pin on the PE net is left off too, as a plain symbol leaves its PE pin off (POWER, el-0119).
    """
    function = function_of(model, key)
    ports = function_ports(model, function)
    if export_form_of(model).hide_pe:
        ports = tuple(p for p in ports if not is_pe_pin(model, p))
    # one pin, one cell (R6488): the wired port's stays; with none wired a header's port yields to the one stating `connector=`
    wired, header = connected_ports(model), function_role(model, function).pin_group
    to, free = _yields_to(model)
    joined = {function for _, function in port_joins(model)}  # its own name shows beside its wired header pin's (R6661)
    ports = tuple(p for p in ports if p in wired or p in joined or not same_pin_in(model, (p,), free if header and port_is_unused(model, p) else to))
    idle_edge = function_is_unused(model, function) and function in live_boundary_functions(model)
    return tuple(p for p in ports if idle_edge or not (port_is_unused(model, p) and hides_unused_pins(model, function)))


def hidden_box_ports(model: Model, kit: Mapping[PickKey, Pick]) -> frozenset[Id[Terminal]]:
    """The ports a generic box of `kit` leaves off by choice, unused or on the PE net (`box_ports`): no pin stands for them, so they are undrawn."""
    return frozenset(
        p
        for key, pick in kit.items()
        if is_generic_box(pick.key)
        for f in (key, *pick.members)
        for p in set(held_ports(model, f)) - set(box_ports(model, f))
    )


def is_known(model: Model, key: PickKey) -> bool:
    """Whether `model` has the function or the port the key names."""
    return _function(model, key) is not None or port_function(model, cast("Id[Terminal]", key)) is not None
