"""The potentials one physical net carries: the one read `power_kind` takes."""

from fransys_model.derive.facts.closure import PhysicalNet, net_of
from fransys_model.derive.facts.net_facts import is_earth_net, net_potential
from fransys_model.kernel import DIGEST_CACHE_SIZE, digest_cached
from fransys_model.vocab.tables import nodes
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab.core import Terminal


@digest_cached(DIGEST_CACHE_SIZE)
def _carried(model: Model) -> frozendict[Id[Terminal], frozenset[str]]:
    """Each physical net's potentials, the net keyed by its first port."""
    found: dict[Id[Terminal], set[str]] = {}
    for net in nodes(model).values():
        potential = net_potential(model, net.id)
        if potential is None:
            continue
        for port in net.ports:
            physical = net_of(model, port)
            if physical is not None:
                found.setdefault(physical.ports[0], set()).add(potential)
    return frozendict({first: frozenset(names) for first, names in found.items()})


def physical_potentials(model: Model, physical: PhysicalNet) -> frozenset[str]:
    """The potentials the declared nets on `physical` carry; cached."""
    return _carried(model).get(physical.ports[0], frozenset())


@digest_cached(DIGEST_CACHE_SIZE)
def pe_firsts(model: Model) -> frozenset[Id[Terminal]]:
    """The first port of each physical net holding a port of an earth net."""
    physical = (net_of(model, port) for net in nodes(model).values() if is_earth_net(model, net.id) for port in net.ports)
    return frozenset(net.ports[0] for net in physical if net is not None)


def on_pe_net(model: Model, port: Id[Terminal]) -> bool:
    """Whether `port` lies on a physical net holding a port of an earth net."""
    physical = net_of(model, port)
    return physical is not None and physical.ports[0] in pe_firsts(model)
