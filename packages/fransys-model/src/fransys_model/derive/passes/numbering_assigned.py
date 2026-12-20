"""The assigned-designation half of the numbering pass: first free `code + n` per sibling group."""

from typing import TYPE_CHECKING

from fransys_model.derive.designation_label import (
    own_designation_or_none,
    takes_parents_designation,
)
from fransys_model.derive.facts.house_settings import designation_form_of
from fransys_model.derive.facts.item_predicates import item_class_code
from fransys_model.derive.facts.unit_index import item_unit
from fransys_model.derive.facts.units import designating_ancestors
from fransys_model.derive.passes.numbering_units import instance_tags_in, product_levels
from fransys_model.kernel import Model, make_id
from fransys_model.refdef import Aspect, Level, allocate
from fransys_model.vocab.facets.assigned_designation import AssignedDesignationFacet

if TYPE_CHECKING:
    from fransys_model.vocab.core import Item


def _taken_texts(model: Model, siblings: list[Item]) -> set[str]:
    taken = {text for item in siblings if (text := own_designation_or_none(model, item)) is not None}
    if siblings and not designating_ancestors(model, siblings[0].id):
        taken |= instance_tags_in(model, item_unit(model, siblings[0].id))  # One count with the instances
    return taken


def _assigned_facet(item: Item, level: Level) -> AssignedDesignationFacet:
    key = (*item.key, "assigned_designation")
    return AssignedDesignationFacet(id=make_id(AssignedDesignationFacet, key), key=key, subject=item.id, level=level)


def assigned_facets(
    model: Model,
    siblings: list[Item],
    reserved: frozenset[str],
) -> list[AssignedDesignationFacet]:
    """One `facet.assigned_designation` for each unnumbered sibling that can be numbered.

    Each takes the first free `code + str(n)` from `[designation] number_start`.
    An item with an own text is skipped and its text taken; an accessory uses up no number.
    """
    taken = product_levels(_taken_texts(model, siblings))
    held = product_levels(reserved)
    first = designation_form_of(model).number_start
    numbered: list[AssignedDesignationFacet] = []
    for item in sorted(siblings, key=lambda item: item.key):
        if own_designation_or_none(model, item) is not None or takes_parents_designation(model, item.id):
            continue
        code = item_class_code(model, item.id)
        if not code:
            continue
        level = Level(Aspect.PRODUCT, code, allocate(Aspect.PRODUCT, code, taken, held, first=first))
        taken.add(level)
        numbered.append(_assigned_facet(item, level))
    return numbered
