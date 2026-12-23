"""The one reader of `Mate` as port pairs: which port of one side meets which of the other."""

from fransys_model.kernel import DIGEST_CACHE_SIZE, Id, digest_cached
from fransys_model.vocab.tables import HasTables, mates, terminals
lazy from fransys_model.vocab.connectivity import Mate
lazy from fransys_model.vocab.core import Terminal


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
