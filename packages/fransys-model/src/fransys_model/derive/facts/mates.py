"""The one reader of `Mate` as port pairs: which port of one side meets which of the other."""

from fransys_model.kernel import DIGEST_CACHE_SIZE, Id, digest_cached
from fransys_model.layout import ConnectorView
from fransys_model.vocab.tables import HasTables, mates, terminals
lazy from fransys_model.kernel import Model
lazy from fransys_model.vocab.connectivity import Mate
lazy from fransys_model.vocab.core import Terminal

from .connector_views import view_in
from .item_of_port import item_of_port
from .unit_index import item_unit
from .units import unit_encloses


@digest_cached(DIGEST_CACHE_SIZE)
def mate_pairs(model: HasTables) -> tuple[tuple[Id[Mate], Id[Terminal], Id[Terminal]], ...]:
    """Each mate's `(mate, a port, b port)` pairs, ports of equal name, in the tables' order."""
    by_function: dict[Id[object], dict[str, Id[Terminal]]] = {}
    for port in terminals(model).values():
        by_function.setdefault(port.function, {})[port.name] = port.id
    found: list[tuple[Id[Mate], Id[Terminal], Id[Terminal]]] = []
    for mate in mates(model).values():
        side_a, side_b = by_function.get(mate.a, {}), by_function.get(mate.b, {})
        found += [(mate.id, port, side_b[name]) for name, port in side_a.items() if name in side_b]
    return tuple(found)


@digest_cached(DIGEST_CACHE_SIZE)
def touching_pairs(model: Model) -> tuple[tuple[Id[Terminal], Id[Terminal]], ...]:
    """Each mated pin pair with one side in a unit below the other's, the outer pin first; no single-pin view touches (MATE-TOUCHING)."""
    units = {p: item_unit(model, item_of_port(model, p)) for _, a, b in mate_pairs(model) for p in (a, b)}
    both = ((a, b) for _, x, y in mate_pairs(model) for a, b in ((x, y), (y, x)))
    boxed = {p for p, u in units.items() if view_in(model, terminals(model)[p].function, u) is ConnectorView.BOX}
    return tuple((a, b) for a, b in both if a in boxed and b in boxed and unit_encloses(model, units[a], units[b]))
