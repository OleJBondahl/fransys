"""The junction fact: the junction items, each with the terminal it joins (decision 0487-R); a junction stands at that pin (R5986)."""

from fransys_model.derive.facts.item_of_port import item_of_port
from fransys_model.kernel import DIGEST_CACHE_SIZE, Id, Model, digest_cached
from fransys_model.vocab.tables import junctions, terminals
lazy from fransys_model.vocab.core import Item, Terminal


@digest_cached(DIGEST_CACHE_SIZE)
def junction_pins(model: Model) -> frozendict[Id[Item], Id[Terminal]]:
    """Each junction item with the device terminal it joins, built once per model digest."""
    return frozendict({record.item: record.at for record in junctions(model).values()})


def junction_at(model: Model, port: Id[Terminal]) -> Id[Terminal]:
    """The pin a junction's `port` stands at; any other port stands at itself."""
    return junction_pins(model).get(item_of_port(model, port), port)


@digest_cached(DIGEST_CACHE_SIZE)
def junction_ports(model: Model) -> frozendict[Id[Terminal], tuple[Id[Terminal], ...]]:
    """Each pin a junction stands at, with the junction terminals there, built once per model digest."""
    found: dict[Id[Terminal], list[Id[Terminal]]] = {}
    for port in terminals(model):
        if (at := junction_at(model, port)) != port:
            found.setdefault(at, []).append(port)
    return frozendict({at: tuple(held) for at, held in found.items()})
