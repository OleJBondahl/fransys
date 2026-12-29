"""A function with nothing connected is drawn on no page (layout-0218, model-0226).

Layout leaves it off the page.
"""

from collections import Counter
from typing import Any

from fransys_model.derive.facts.same_pin import same_pin_in
from fransys_model.derive.indexes import build_indexes
from fransys_model.kernel import DIGEST_CACHE_SIZE, digest_cached
from fransys_model.vocab.tables import functions
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab.core import Function


def function_is_loose(model: Model, function: Id[Function]) -> bool:
    """Whether nothing is connected to `function`: it is drawn on no page.

    A port is connected by a conductor or a net of two or more ports, on it or on another port of its
    connector pin (`same_pin`). One connected pole keeps its item's same-kind functions.
    """
    return function in _loose(model)


@digest_cached(DIGEST_CACHE_SIZE)
def _loose(model: Model) -> frozenset[Id[Function]]:
    indexes = build_indexes(model)
    ports_on = _connected_ports(model)
    on = {f for f, ports in indexes.ports_by_function.items() if not ports_on.isdisjoint(ports) or same_pin_in(model, ports, ports_on)}
    table = functions(model)
    live = {(table[f].item, table[f].kind) for f in on if f in table}
    return frozenset(f for f, record in table.items() if f not in on and (record.item, record.kind) not in live)


def _connected_ports(model: Model) -> frozenset[Id[Any]]:
    """The ports a conductor or a net of two or more ports connects."""
    indexes = build_indexes(model)
    size = Counter(net for nets in indexes.nets_by_port.values() for net in nets)
    return frozenset(
        {
            *(port for port, found in indexes.conductors_by_port.items() if found),
            *(port for port, nets in indexes.nets_by_port.items() if any(size[net] > 1 for net in nets)),
        }
    )
