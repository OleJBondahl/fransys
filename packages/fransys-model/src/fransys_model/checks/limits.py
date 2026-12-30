"""Validator: nothing is larger than `vocab.limits` says Fransys handles (R7100).

The members of a parallel group are the one limit not here: the model keeps no group, so `fr.parallel` checks it.
"""

from collections import Counter
from typing import TYPE_CHECKING, Any, Final

from fransys_model.derive.designation import can_print_designation, reference_designation
from fransys_model.derive.designation_label import designation_holder
from fransys_model.derive.facts.cores import conductor_count
from fransys_model.derive.facts.item_predicates import cable_items, terminal_items
from fransys_model.derive.facts.strips import strip_of
from fransys_model.derive.lookups import unit_chain
from fransys_model.vocab.codes import finding
from fransys_model.vocab.facets.cable import CableProductFacet
from fransys_model.vocab.finding_ref import ref
from fransys_model.vocab.limits import LIMITS
from fransys_model.vocab.tables import aspect_nodes, conductors, facets_of, functions, items, terminals, units
lazy from fransys_model.kernel import Finding, findings_sorted

if TYPE_CHECKING:
    from collections.abc import Iterator

    from fransys_model.kernel import Id, Model
    from fransys_model.refdef import Level
    from fransys_model.vocab.templates import Part

LIMIT_EXCEEDED: Final[str] = "LIMIT_EXCEEDED"

type _Size = tuple[Id[Any], str, int, int]
"""The thing, what is counted, its size and the limit."""


def _names(model: Model) -> Iterator[_Size]:
    """Each written segment: a device, cable or strip tag, a unit tag, a location or group label."""
    written: list[tuple[Id[Any], Level | None]] = [(one.id, one.tag) for one in (*items(model).values(), *units(model).values())]
    written += [(node.id, node.label) for node in aspect_nodes(model).values()]
    for key, level in written:
        if level is not None:
            yield key, f"characters in the name {level.text!r}", len(level.text), LIMITS.name


def _designations(model: Model) -> Iterator[_Size]:
    for item in items(model):
        if can_print_designation(model, item) and designation_holder(model, item) == item:
            yield item, "characters in its designation", len(reference_designation(model, item)), LIMITS.designation


def _counted(model: Model) -> Iterator[_Size]:
    for unit in units(model):
        yield unit, "levels of units", len(unit_chain(model, unit)), LIMITS.unit_levels
    strip_terminals = terminal_items(model)
    owner = {key: functions(model)[port.function].item for key, port in terminals(model).items()}
    for item, count in Counter(item for item in owner.values() if item not in strip_terminals).items():
        yield item, "pins", count, LIMITS.pins
    for strip, count in Counter(strip_of(model, item) for item in strip_terminals).items():
        if strip is not None:
            yield strip, "terminals", count, LIMITS.strip_terminals
    ends = Counter(end for wire in conductors(model).values() for end in (wire.a, wire.b))
    for port, count in ends.items():
        if owner[port] not in strip_terminals:
            yield port, "conductors at this pin", count, LIMITS.pin_conductors
    products: dict[Id[Part] | None, CableProductFacet] = {facet.subject: facet for facet in facets_of(model, CableProductFacet).values()}
    for cable in cable_items(model):
        yield cable, "cores", conductor_count(products[items(model)[cable].part]), LIMITS.cable_cores


def check_limits(model: Model) -> tuple[Finding, ...]:
    """Check no size is past `vocab.limits.LIMITS`; `LIMIT_EXCEEDED` (`ERROR`), one per thing and size."""
    return findings_sorted(
        [
            finding(LIMIT_EXCEEDED, (key,), f"{ref(key)} has {size} {what}; the limit is {limit}")
            for sizes in (_names(model), _designations(model), _counted(model))
            for key, what, size, limit in sizes
            if size > limit
        ]
    )
