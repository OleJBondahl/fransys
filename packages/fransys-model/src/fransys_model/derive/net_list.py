"""The nets list: one row a pin, under the running number of its net (R7463)."""

from fransys_model.kernel import value
from fransys_model.vocab.tables import nodes, terminals
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab.core import Terminal, Unit

from .designation import port_designation
from .facts.closure import joined_nets, physical_nets, required_groups
from .facts.item_of_port import item_of_port
from .facts.junctions import junction_at
from .facts.units import unit_items
from .order import nets_in_order
from .placement_reads import port_name
from .unit_nodes import own_records


@value
class NetRow:
    """One pin of one net: the net's number in this list, its declared names, the pin's designation and name."""

    net: int
    name: tuple[str, ...]
    designation: str
    pin: str


def net_list_rows(model: Model, *, unit: Id[Unit] | None = None) -> tuple[NetRow, ...]:
    """One `NetRow` per pin, by net: a junction's port is no pin, and a net of one pin is listed.

    A unit's joins and names are those authored in the unit, so a parent adds neither.

    Args:
        model: The frozen, numbered model to read.
        unit: The unit whose pins to list, in its own tags; `None` is every pin of the model.

    Raises:
        SchemaError: `unit` is no unit, or an item has no designation.
    """
    if unit is None:
        nets = physical_nets(model)
    else:
        held = unit_items(model, unit)
        inside = {port for port in terminals(model) if item_of_port(model, port) in held}
        joined = joined_nets(model, [group for group in required_groups(own_records(model, unit)) if inside.issuperset(group)])
        nets = tuple(net for net in joined if net.ports[0] in inside)
    declared: dict[Id[Terminal], list[str]] = {}
    for node in nodes(own_records(model, unit)).values():
        if (name := node.name) is not None:
            for port in node.ports:
                declared.setdefault(port, []).append(name)
    found = []
    for net in nets:
        pins = [
            (port_designation(model, port, unit=unit), port_name(model, port), terminals(model)[port].key)
            for port in net.ports
            if junction_at(model, port) == port
        ]
        if pins:
            found.append(([name for port in net.ports for name in declared.get(port, ())], pins))
    return tuple(
        NetRow(net=number, name=names, designation=designation, pin=pin)
        for number, (names, pins) in enumerate(nets_in_order(found), start=1)
        for designation, pin, _ in pins
    )
