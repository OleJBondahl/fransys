"""The one home of a declared net that crosses a unit boundary (BOARD-NETS-FINDING, layout-0322).

A declared `Node` joins pins; its ports in items declared in two or more units cross a boundary,
which only a conductor or a mate may do. A net that a conductor or mate already joins into one
physical net is realised and no crossing; the PE net is never one.
"""

from fransys_model.derive.facts.closure import net_of
from fransys_model.derive.facts.net_facts import is_earth_net
from fransys_model.derive.facts.roles import is_pe_port
from fransys_model.derive.facts.unit_index import declared_unit, unit_index
from fransys_model.kernel import DIGEST_CACHE_SIZE, digest_cached
from fransys_model.vocab.tables import functions, items, nodes, terminals
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab.connectivity import Node
lazy from fransys_model.vocab.core import Function, Terminal


def _spans_units(model: Model, net: Node) -> bool:
    """Whether the net's ports fall in items declared in two or more units."""
    all_ports, all_functions, all_items = terminals(model), functions(model), items(model)
    return len({declared_unit(all_items[all_functions[all_ports[p].function].item]) for p in net.ports}) > 1


def _unrealised(model: Model, net: Node) -> bool:
    """Whether the net's ports fall into more than one physical net (not the PE net)."""
    return len({net_of(model, p) for p in net.ports}) > 1 and not is_earth_net(model, net.id)


@digest_cached(DIGEST_CACHE_SIZE)
def net_crossings(model: Model) -> frozendict[Id[Node], tuple[Id[Terminal], ...]]:
    """Each unrealised declared net with ports in two or more declared units -> the ports to name.

    Those are its ports on a unit's boundary function, else all its ports; a net inside one unit
    or joined by conductors into one physical net is no key.
    """
    all_ports = terminals(model)
    boundary = {f for found in unit_index(model).boundary_of.values() for f in found}
    found: dict[Id[Node], tuple[Id[Terminal], ...]] = {}
    for net in nodes(model).values():
        if _spans_units(model, net) and _unrealised(model, net):
            on_boundary = tuple(p for p in net.ports if all_ports[p].function in boundary)
            found[net.id] = on_boundary or net.ports
    return frozendict(found)


def crossing_functions(model: Model) -> frozenset[Id[Function]]:
    """The functions that carry a port of a net that crosses a unit boundary."""
    all_ports = terminals(model)
    return frozenset(all_ports[p].function for held in net_crossings(model).values() for p in held)


def earth_carried_functions(model: Model) -> frozenset[Id[Function]]:
    """The functions on a PE net spanning units, with no other port but PE pins: earth is declared (G08-POWER, model-0403)."""
    carried = {p for net in nodes(model).values() if is_earth_net(model, net.id) and _spans_units(model, net) for p in net.ports}
    uncarried = {record.function for port, record in terminals(model).items() if port not in carried and not is_pe_port(model, port)}
    return frozenset({terminals(model)[p].function for p in carried} - uncarried)


def earth_net_functions(model: Model) -> frozenset[Id[Function]]:
    """The functions with a port on a declared earth net."""
    return frozenset(terminals(model)[p].function for net in nodes(model).values() if is_earth_net(model, net.id) for p in net.ports)
