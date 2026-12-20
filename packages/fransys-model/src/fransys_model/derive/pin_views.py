"""The connector pins drawn as views and the connector gender (KIT-FACTS).

One home for what the old engine decided about a connector's pins at three points of its read step.
"""

lazy from collections.abc import Mapping
lazy from collections.abc import Set as AbstractSet

from fransys_model.derive.carried_functions import accessory_functions
from fransys_model.derive.facts.conductor_facts import conductor_ends
from fransys_model.derive.facts.roles import function_role
from fransys_model.derive.facts.unit_reach import live_boundary_functions
from fransys_model.derive.indexes import build_indexes
from fransys_model.derive.lookups import connector_facets
from fransys_model.derive.order_kit import (
    pin_items_in_order,
)
from fransys_model.derive.rows_pin_views import PinView
from fransys_model.vocab.tables import functions, terminals
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab.core import Function, Item, Terminal
lazy from fransys_model.vocab.templates import FunctionTemplate

__all__ = ["box_joined_connectors", "connector_pin_views", "template_gender"]


def box_joined_connectors(model: Model, box_items: AbstractSet[Id[Item]]) -> frozenset[Id[Function]]:
    """The connector functions drawn as pins of their item's box, a hop of a box chain.

    A connector of an item in `box_items` joins when it is wired and every conductor at it ends on another such item.
    """
    indexes, table, ports = build_indexes(model), functions(model), terminals(model)
    reached: dict[Id[Function], set[Id[Item]]] = {}
    for port, function in _pins(model).items():
        for conductor in indexes.conductors_by_port.get(port, ()):
            far = [end for end in conductor_ends(model, conductor) if end != port]
            reached.setdefault(function, set()).update(table[ports[end].function].item for end in far)
    return frozenset(f for f, items in reached.items() if table[f].item in box_items and items <= box_items - {table[f].item})


def template_gender(model: Model, template: Id[FunctionTemplate] | None) -> str | None:
    """The connector facet's gender of a function template, `None` without one."""
    shape = None if template is None else connector_facets(model).get(template)
    return None if shape is None or shape.connector.gender is None else shape.connector.gender.name.lower()


def connector_pin_views(model: Model, wired: AbstractSet[Id[Terminal]]) -> tuple[PinView, ...]:
    """One row per pin of each connector function, in port id order.

    A pin is drawn if it is in `wired`, or it is on a unit boundary whose function
    has no such pin. `wired` is the engine's set of ports on kept connections.
    """
    pins = _pins(model)
    edges = live_boundary_functions(model)
    kept = _kept(pins, wired, edges)
    table = functions(model)
    return tuple(
        PinView(
            port=port,
            function=function,
            item=table[function].item,
            name=terminals(model)[port].name,
            gender=template_gender(model, table[function].template) or "",
            drawn=port in kept,
        )
        for port, function in pin_items_in_order(pins)
    )


def _pins(model: Model) -> dict[Id[Terminal], Id[Function]]:
    """Each port of a connector function but an accessory's, with its function."""
    by_function = build_indexes(model).ports_by_function
    left_off = frozenset(accessory_functions(model))
    return {
        port: function.id
        for function in functions(model).values()
        if function_role(model, function.id).pin_group and function.id not in left_off
        for port in by_function.get(function.id, ())
    }


def _kept(
    pins: Mapping[Id[Terminal], Id[Function]],
    wired: AbstractSet[Id[Terminal]],
    edges: AbstractSet[Id[Function]],
) -> frozenset[Id[Terminal]]:
    """The wired pins, then every pin of a boundary function with none."""
    kept = {port for port in pins if port in wired}
    live = {pins[port] for port in kept}
    return frozenset(kept | {port for port, f in pins.items() if f in edges and f not in live})
