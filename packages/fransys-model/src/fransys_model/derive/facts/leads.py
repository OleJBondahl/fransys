"""The connector items fitted on their parent's own leads (model-0172).

Lives in `derive.facts` so `derive.designation` reads one fact: a LEAD conductor joins a pin of
the item to a port of the item's parent device.
"""

from typing import TYPE_CHECKING

from fransys_model.derive.facts.children import parent_item
from fransys_model.derive.facts.item_of_port import item_of_port
from fransys_model.kernel import DIGEST_CACHE_SIZE, Id, digest_cached
from fransys_model.vocab.enums import ConductorKind
from fransys_model.vocab.tables import conductors

if TYPE_CHECKING:
    from fransys_model.kernel import Model
    from fransys_model.vocab.core import Item


@digest_cached(DIGEST_CACHE_SIZE)
def _fitted_items(model: Model) -> frozenset[Id[Item]]:
    found: set[Id[Item]] = set()
    for conductor in conductors(model).values():
        if conductor.kind is not ConductorKind.LEAD:
            continue
        for here, there in ((conductor.a, conductor.b), (conductor.b, conductor.a)):
            item = item_of_port(model, here)
            if parent_item(model, item) == item_of_port(model, there):
                found.add(item)
    return frozenset(found)


def fitted_on_leads(model: Model, item: Id[Item]) -> bool:
    """Whether `item` is a connector fitted on its parent's leads.

    True when a LEAD conductor ends in a port of `item` and its other end is a port of
    `item`'s `parent`. Unknown `item`: `False`.
    """
    return item in _fitted_items(model)
