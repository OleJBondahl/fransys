"""What a container reads of a complete unit: its wired ports inside and out, its offers (EL-7).

Facts over any `HasTables`, so the author asks them of a draft view at `d.add` (spec M4); each
is uncached on a view.
"""

from collections import Counter

from fransys_model.derive.facts.children import unit_parent
from fransys_model.derive.facts.conductor_facts import is_bridge
from fransys_model.derive.facts.item_of_port import item_of_port
from fransys_model.derive.facts.units import boundary, crosses_unit
from fransys_model.vocab.tables import HasTables, conductors, units, unused_boundaries
lazy from fransys_model.kernel import Id
lazy from fransys_model.vocab.core import Function, Terminal, Unit


def wired_inside_outside(model: HasTables) -> tuple[Counter[Id[Terminal]], Counter[Id[Terminal]]]:
    """The wired conductors at each port that stay within one unit, and those that cross a unit boundary; a bridge is no wiring."""
    inside: Counter[Id[Terminal]] = Counter()
    outside: Counter[Id[Terminal]] = Counter()
    # a bridge sits in the bridge slot and takes no clamping unit, as `terminal_rows` counts
    for conductor in (c for c in conductors(model).values() if not is_bridge(model, c.id)):
        for end, other in ((conductor.a, conductor.b), (conductor.b, conductor.a)):
            crossing = crosses_unit(model, item_of_port(model, end), item_of_port(model, other))
            (outside if crossing else inside)[end] += 1
    return inside, outside


def unused_functions(model: HasTables) -> frozenset[Id[Function]]:
    """The functions declared unused on purpose (`UnusedBoundary`)."""
    return frozenset(record.function for record in unused_boundaries(model).values())


def nested_boundary_functions(model: HasTables, unit: Id[Unit] | None) -> frozenset[Id[Function]]:
    """The boundary functions of the units nested directly in `unit`."""
    nested = (child for child in units(model) if unit_parent(model, child) == unit)
    return frozenset(function for child in nested for function in boundary(model, child))


def live_boundary_functions(model: HasTables) -> frozenset[Id[Function]]:
    """The boundary functions of every unit, less those an `UnusedBoundary` record waives."""
    edges = {function for unit in units(model) for function in boundary(model, unit)}
    return frozenset(edges - unused_functions(model))
