"""The potentials one physical net carries: the one read `power_kind` takes."""

from fransys_model.derive.facts.closure import PhysicalNet, net_of
from fransys_model.derive.facts.net_facts import is_earth_net, net_potential
from fransys_model.kernel import DIGEST_CACHE_SIZE, digest_cached
from fransys_model.vocab.tables import nodes
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab.connectivity import Node
lazy from fransys_model.vocab.core import Terminal


@digest_cached(DIGEST_CACHE_SIZE)
def _carried(model: Model) -> frozendict[Id[Terminal], frozendict[str, tuple[Id[Node], ...]]]:
    """Each physical net's potentials with their declared nets, the net keyed by its first port."""
    found: dict[Id[Terminal], dict[str, set[Id[Node]]]] = {}
    for net in nodes(model).values():
        potential = net_potential(model, net.id)
        if potential is None:
            continue
        for port in net.ports:
            physical = net_of(model, port)
            if physical is not None:
                by_name = found.setdefault(physical.ports[0], {})
                by_name.setdefault(potential, set()).add(net.id)
    return frozendict({first: frozendict({name: tuple(sorted(ids)) for name, ids in by_name.items()}) for first, by_name in found.items()})


def physical_potentials(model: Model, physical: PhysicalNet) -> frozendict[str, tuple[Id[Node], ...]]:
    """The potentials the declared nets on `physical` carry, each with its net ids; cached."""
    return frozendict(_carried(model).get(physical.ports[0], {}))


def pe_firsts(model: Model) -> frozenset[Id[Terminal]]:
    """The first port of each physical net holding a port of an earth net."""
    physical = (net_of(model, port) for net in nodes(model).values() if is_earth_net(model, net.id) for port in net.ports)
    return frozenset(net.ports[0] for net in physical if net is not None)


def on_pe_net(model: Model, port: Id[Terminal]) -> bool:
    """Whether `port` lies on a physical net holding a port of an earth net."""
    physical = net_of(model, port)
    return physical is not None and physical.ports[0] in pe_firsts(model)
