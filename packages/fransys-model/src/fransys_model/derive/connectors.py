"""Board connectors: the query behind a connector list.

See vocabulary.md 6 and derive-queries-structure.md.
"""

from typing import TYPE_CHECKING
lazy from collections.abc import Collection

from fransys_model.derive.facts.roles import function_role
from fransys_model.derive.facts.unit_index import item_unit
from fransys_model.vocab.tables import functions, items, nodes
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab.aspects import AspectNode
lazy from fransys_model.vocab.core import Function, Item, Unit

from .designation import (
    connector_designation,
    port_marking,
    unit_list_context,
)
from .designation_connector import connector_ports
from .facts.mates import mate_pairs
from .facts.same_pin import same_pin
from .far_ends import far_ends
from .indexes import build_indexes
from .location_text import port_designation_in
from .lookups import connector_facets, descendants, net_name, require, scope_context
from .order import in_designation_order, natural_key
from .order_ladder import ladder_key
from .report_scope import unit_boards
from .rows import ConnectorPin, ConnectorRow
from .structure import boards
from .texts.context import PrintContext

if TYPE_CHECKING:
    from fransys_model.vocab.connectivity import Node
    from fransys_model.vocab.core import Terminal
    from fransys_model.vocab.facets.connector import ConnectorFacet


def connector_rows(
    model: Model,
    board: Id[Item] | None = None,
    *,
    unit: Id[Unit] | None = None,
    context: Id[AspectNode] | None = None,
    design: bool = False,
) -> tuple[ConnectorRow, ...]:
    """One `ConnectorRow` per connector of `board`, or of every board of the scope (`boards`, `unit_boards`) with `None`.

    A connector is a `connector`-kind `Function` of `board` or a descendant whose template carries a
    `connector` facet. `designation` is `connector_designation`: the item's own, or
    `<item designation>-<label>` for an item with two or more connector functions. Rows sort by
    `(designation, connector id)`. A pin's `net` the declared net listing its port. `pins` sort by
    marking, digits first by value. `context` (default `None`, full paths) is the location the list
    prints against. `unit` is the unit whose document prints it: inside it reads unit-relative, and `context` is ignored once `unit` has one.
    `design` is true for a unit design set: an end outside `unit` prints empty.

    Raises:
        SchemaError: `board` is not an item of `model`, or an item shown has no designation.
    """
    if board is None:
        scope = boards(model) if unit is None else unit_boards(model, unit)
        scoped = ((each, scope_context(model, each, unit, context)) for each in scope)
        return tuple(row for each, where in scoped for row in connector_rows(model, each, unit=unit, context=where, design=design))
    require(items(model).get(board), "item", board)
    idx = build_indexes(model)
    on_board = {board, *descendants(idx.children_by_item, board)}
    return connector_rows_of(model, on_board, unit=unit, context=context, design=design)


def connector_items(model: Model) -> tuple[Id[Item], ...]:
    """Every item with a connector function of a `connector`-faceted template, designation order.

    The items a connector table can be headed by; `unit_connector_items` keeps a unit's own.
    """
    shapes = connector_facets(model)
    found = {
        function.item
        for function in functions(model).values()
        if function_role(model, function.id).pin_group and function.template is not None and function.template in shapes
    }
    return in_designation_order(model, found)


def connector_item(model: Model, connector: Id[Function]) -> Id[Item]:
    """The item that owns the connector function `connector`.

    Raises:
        SchemaError: `connector` is not a function of `model`.
    """
    return require(functions(model).get(connector), "function", connector).item


def unit_connector_items(model: Model, unit: Id[Unit]) -> tuple[Id[Item], ...]:
    """The `connector_items` `unit` owns directly, never a nested unit's (as `unit_boards`)."""
    return tuple(item for item in connector_items(model) if item_unit(model, item) == unit)


def _declared_nets(model: Model) -> dict[Id[Terminal], list[tuple[str, Id[Node]]]]:
    """Each port with the declared nets that list it, as `(name, id)`."""
    declared: dict[Id[Terminal], list[tuple[str, Id[Node]]]] = {}
    for net in nodes(model).values():
        for port in net.ports:
            declared.setdefault(port, []).append((net_name(net), net.id))
    return declared


def _connectors_on(model: Model, on_board: set[Id[Item]]) -> list[tuple[Function, ConnectorFacet]]:
    """Each connector function of the items `on_board` with its shape, in table order."""
    shapes = connector_facets(model)
    found = []
    for function in functions(model).values():
        shape = None if function.template is None else shapes.get(function.template)
        if shape is not None and function_role(model, function.id).pin_group and function.item in on_board:
            found.append((function, shape))
    return found


def connector_rows_of(
    model: Model,
    item_ids: Collection[Id[Item]],
    *,
    unit: Id[Unit] | None = None,
    context: Id[AspectNode] | None = None,
    design: bool = False,
) -> tuple[ConnectorRow, ...]:
    """One `ConnectorRow` per connector function of exactly the items `item_ids`, sorted.

    `connector_rows` is this over a board and its descendants; the rest is its contract.
    """
    ctx = PrintContext(reading=unit, location=unit_list_context(model, unit, context), design=design)
    declared = _declared_nets(model)
    rows = []
    for function, shape in _connectors_on(model, set(item_ids)):
        rows.append(
            ConnectorRow(
                connector=function.id,
                designation=connector_designation(model, function.id, unit=unit),
                style=shape.style,
                pincount=len(shape.connector.terminals),
                gender=shape.connector.gender,
                pins=_pins(model, function.id, declared, ctx),
            )
        )
    return tuple(sorted(rows, key=lambda row: (natural_key(row.designation), ladder_key(model, row.connector))))


def _pins(
    model: Model,
    connector: Id[Function],
    declared: dict[Id[Terminal], list[tuple[str, Id[Node]]]],
    ctx: PrintContext,
) -> tuple[ConnectorPin, ...]:
    pins = []
    for port in connector_ports(model, connector):
        marking = port_marking(model, port, list_end=True)
        wired = same_pin(model, port)
        nets = [net for each in wired for net in declared.get(each, ())]
        pins.append(
            ConnectorPin(
                port=port,
                marking=marking,
                net=min(nets)[0] if nets else None,
                ends=_pin_ends(model, wired, ctx),
                mate=_partner(model, wired, ctx),
            )
        )
    return tuple(sorted(pins, key=lambda pin: ladder_key(model, pin.port)))


def _partner(model: Model, ports: tuple[Id[Terminal], ...], ctx: PrintContext) -> str | None:
    """The pin mated to one of `ports`, as this list prints it; `None` when none is mated."""
    far = next((b for _, x, y in mate_pairs(model) for a, b in ((x, y), (y, x)) if a in ports), None)
    return None if far is None else port_designation_in(model, far, ctx.location, unit=ctx.reading)


def _pin_ends(
    model: Model,
    ports: tuple[Id[Terminal], ...],
    ctx: PrintContext,
) -> tuple[str, ...]:
    """The far ends of every conductor on `ports`, one pin's `same_pin`, as a terminal row's."""
    held = build_indexes(model).conductors_by_port
    landed = tuple(conductor for port in ports for conductor in held.get(port, ()))
    return far_ends(model, ports, landed, ctx)[1]
