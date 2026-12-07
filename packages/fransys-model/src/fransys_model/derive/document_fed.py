"""The own top-level items a unit's interface strips feed: they print on the unit's pages (R316).

A feed never lands on or passes an item by others (owner 2026-11-15, R2368): a by-others set prints on
the system document. `function_scopes` keys each such item's set by its feeding unit (`feeders`).
"""

from collections import defaultdict

from fransys_model.derive.facts.item_of_port import item_of_port
from fransys_model.vocab.tables import conductors, units
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab.core import Item, Unit

from .document_sets import unit_has_printer
from .facts.unit_index import item_unit
from .facts.units import external, item_root
from .lookups import strip_set
from .memo import Memo

__all__ = ["fed_items", "feeders", "printed_feeders"]


def _links(model: Model) -> dict[Id[Item], set[Id[Item]]]:
    """Each root item to the root items a conductor joins it to."""
    links: dict[Id[Item], set[Id[Item]]] = defaultdict(set)
    for conductor in conductors(model).values():
        a = item_root(model, item_of_port(model, conductor.a))
        b = item_root(model, item_of_port(model, conductor.b))
        links[a].add(b)
        links[b].add(a)
    return links


_links_of = Memo(_links)


def _fed(model: Model, unit: Id[Unit]) -> frozenset[Id[Item]]:
    """The top-level items reached from `unit`'s own strips through top-level items alone."""
    links = _links_of(model)
    seen: set[Id[Item]] = set()
    todo = [item_root(model, s) for s in strip_set(model) if item_unit(model, s) == unit]
    while todo:
        for near in links.get(todo.pop(), ()):
            if near not in seen and item_unit(model, near) is None and not external(model, near):
                seen.add(near)
                todo.append(near)
    return frozenset(seen)


fed_items = Memo(_fed)


def _feeders(model: Model) -> dict[Id[Item], tuple[Id[Unit], ...]]:
    """Each fed top-level item to the units whose strips feed it, in unit order."""
    found: dict[Id[Item], list[Id[Unit]]] = defaultdict(list)
    for unit in units(model):
        for item in fed_items(model, unit):
            found[item].append(unit)
    return {item: tuple(fed) for item, fed in found.items()}


feeders = Memo(_feeders)


def printed_feeders(model: Model, item: Id[Item]) -> tuple[Id[Unit], ...]:
    """The units that feed top-level `item` and have a document printing their interior, in unit order."""
    return tuple(u for u in feeders(model).get(item, ()) if unit_has_printer(model, u))
