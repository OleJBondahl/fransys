"""The per-model unit index: every unit, board and harness membership fact, computed once.

`derive.facts.units` reads it, so no query scans the items table per call (decision model-0067).
Cached on `model.digest`, like `vocab.closure`; the index holds ids only.
"""

import dataclasses
from collections import deque
lazy from collections.abc import Iterable
lazy from typing import Any

from fransys_model.derive.facts.children import parent_item, unit_parent
from fransys_model.derive.facts.item_predicates import cable_items
from fransys_model.kernel import DIGEST_CACHE_SIZE, Model, SchemaError, digest_cached, index_ids, parent_chain
from fransys_model.vocab.facets.pcb import PcbFacet
from fransys_model.vocab.tables import HasTables, boundaries, facets_of, items
from fransys_model.vocab.tables import units as units_table
lazy from fransys_model.derive.order_authoring import functions_by_authoring_key
lazy from fransys_model.kernel import Id
lazy from fransys_model.layout import GroupSheet
lazy from fransys_model.vocab.connectivity import Conductor
lazy from fransys_model.vocab.core import Function, Item, Unit
lazy from fransys_model.vocab.supply_system import SupplySystem
lazy from fransys_model.vocab.templates import Part
lazy from fransys_model.vocab.units import Boundary


def require[R](found: R | None, kind: str, target: Id[Any]) -> R:
    """`found`, or the refusal every query gives for an identity id the model does not hold."""
    if found is None:
        msg = f"the id is not a {kind} of the model"
        raise SchemaError(msg, kind=kind, record_id=target)
    return found


def descendants[K](children: frozendict[Id[K], tuple[Id[K], ...]], root: Id[K]) -> list[Id[K]]:
    """Every descendant of `root` by `children`, `root` excluded, sorted."""
    found: list[Id[K]] = []
    queue = deque([root])
    while queue:
        for child in children.get(queue.popleft(), ()):
            found.append(child)
            queue.append(child)
    return sorted(found)


@dataclasses.dataclass(frozen=True, slots=True)
class UnitIndex:
    """Every per-unit and per-item membership fact of one model, for the one digest."""

    # Each unit -> itself and every unit whose `parent` chain reaches it.
    subtree_of: frozendict[Id[Unit], frozenset[Id[Unit]]]
    # Each unit -> the items whose `unit` is in its subtree; a unit with no items maps to empty.
    items_of: frozendict[Id[Unit], frozenset[Id[Item]]]
    # Every external item (it or an ancestor by `Item.parent` has `external=True`) -> its outermost external ancestor.
    external_root: frozendict[Id[Item], Id[Item]]
    # Each unit -> its own root items in the items table's order; a unit with none maps to `()`.
    own_roots: frozendict[Id[Unit], tuple[Id[Item], ...]]
    # Each item with a cable child (is_cable, model-0108) -> those children in `Id` order; no
    # entry otherwise.
    cable_children: frozendict[Id[Item], tuple[Id[Item], ...]]
    # The parts that carry a `pcb` facet.
    pcb_parts: frozenset[Id[Part]]
    # Each unit -> the units whose `subtree_of` holds it, itself included. A unit id the units
    # table does not hold is no key: read `.get(unit, frozenset())` (an item whose `unit` is
    # `None` or unknown is in no unit's subtree).
    containing: frozendict[Id[Unit], frozenset[Id[Unit]]]
    # Each unit -> the functions of its `Boundary` records, once each; `()` if none.
    boundary_of: frozendict[Id[Unit], tuple[Id[Function], ...]]
    # Each unit, or `None` for the top level -> the items whose `unit` is exactly it, in `Id`
    # order; no entry when it has none (`items_of` is the whole subtree).
    own_items: frozendict[Id[Unit] | None, tuple[Id[Item], ...]]
    # Each unit, or `None` for the top level -> the units whose `parent` is it, in `Id` order.
    child_units: frozendict[Id[Unit] | None, tuple[Id[Unit], ...]]


def _external_roots(model: HasTables, all_items: frozendict[Id[Item], Item]) -> frozendict[Id[Item], Id[Item]]:
    """Each external item -> its outermost external ancestor (itself if none above)."""
    roots: dict[Id[Item], Id[Item]] = {}
    for start in all_items:
        # A `parent` naming no item ends the walk, as a root does.
        chain = parent_chain(lambda node: parent if (parent := parent_item(model, node)) in all_items else None, start)
        outer = [node for node in chain if all_items[node].external]
        if outer:
            roots[start] = outer[-1]
    return frozendict(roots)


def _own_roots(model: HasTables, all_items: frozendict[Id[Item], Item], external: frozendict[Id[Item], Id[Item]]) -> dict[Id[Unit], list[Id[Item]]]:
    """Each unit -> its items whose parent is in no unit or another unit, external ones left out."""
    roots: dict[Id[Unit], list[Id[Item]]] = {}
    for record in all_items.values():
        if record.unit is None:
            continue
        parent = parent_item(model, record.id)
        is_root = parent is None or all_items[parent].unit != record.unit
        if is_root and record.id not in external:
            roots.setdefault(record.unit, []).append(record.id)
    return roots


def _containing(
    subtree_of: dict[Id[Unit], frozenset[Id[Unit]]],
) -> frozendict[Id[Unit], frozenset[Id[Unit]]]:
    """Each unit -> the units whose subtree holds it, by inverting `subtree_of` once."""
    above: dict[Id[Unit], set[Id[Unit]]] = {unit: set() for unit in subtree_of}
    for unit, subtree in subtree_of.items():
        for below in subtree:
            above[below].add(unit)
    return frozendict({unit: frozenset(holders) for unit, holders in above.items()})


def _boundary_of(model: HasTables, all_units: frozendict[Id[Unit], Unit]) -> frozendict[Id[Unit], tuple[Id[Function], ...]]:
    """Each unit -> its boundary functions by authoring key, one pass over the `Boundary` table."""
    grouped = index_ids({(record.unit, record.function) for record in boundaries(model).values()})
    return frozendict({unit: functions_by_authoring_key(model, grouped.get(unit, ())) for unit in all_units})


def boundary_unit(model: Model, boundary: Id[Boundary]) -> Id[Unit]:
    """The unit `boundary` belongs to: the one reader of `Boundary.unit`."""
    return boundaries(model)[boundary].unit


@digest_cached(DIGEST_CACHE_SIZE)
def boundary_owners(model: HasTables) -> frozendict[Id[Function], tuple[Id[Unit], ...]]:
    """Each boundary function -> the unit of each of its `Boundary` records, repeats kept."""
    found: dict[Id[Function], list[Id[Unit]]] = {}
    for record in boundaries(model).values():
        found.setdefault(record.function, []).append(record.unit)
    return frozendict({function: tuple(owners) for function, owners in found.items()})


def _group_by_unit[K](
    pairs: Iterable[tuple[Id[Unit] | None, Id[K]]],
) -> frozendict[Id[Unit] | None, tuple[Id[K], ...]]:
    """`pairs` grouped by first element, `None` a key (`index_ids` sorts keys); members sorted."""
    grouped: dict[Id[Unit] | None, list[Id[K]]] = {}
    for key, member in pairs:
        grouped.setdefault(key, []).append(member)
    return frozendict({key: tuple(found) for key, found in grouped.items()})


@digest_cached(DIGEST_CACHE_SIZE)
def unit_index(model: HasTables) -> UnitIndex:
    """The `UnitIndex` of `model`, built once per digest and kept for the last few models.

    Every field holds ids only and is immutable, so a caller may keep or share it freely.
    """
    all_units = units_table(model)
    all_items = items(model)
    children = _group_by_unit((unit_parent(model, unit), unit) for unit in all_units)
    below_of = frozendict({unit: kids for unit, kids in children.items() if unit is not None})
    subtree_of = {unit: frozenset({unit, *descendants(below_of, unit)}) for unit in all_units}

    external = _external_roots(model, all_items)
    by_unit = _group_by_unit((record.unit, record.id) for record in all_items.values())
    roots = _own_roots(model, all_items, external)
    cable_items_ = cable_items(model)
    cables = index_ids((parent, item) for item in all_items if item in cable_items_ and (parent := parent_item(model, item)) is not None)

    return UnitIndex(
        containing=_containing(subtree_of),
        boundary_of=_boundary_of(model, all_units),
        subtree_of=frozendict(subtree_of),
        items_of=frozendict({unit: frozenset(item for below in subtree for item in by_unit.get(below, ())) for unit, subtree in subtree_of.items()}),
        own_items=by_unit,
        child_units=children,
        external_root=external,
        own_roots=frozendict({unit: tuple(roots.get(unit, ())) for unit in all_units}),
        cable_children=cables,
        pcb_parts=frozenset(facet.subject for facet in facets_of(model, PcbFacet).values()),
    )


def item_unit(model: HasTables, item: Id[Item]) -> Id[Unit] | None:
    """The unit `item` is recorded in by `Item.unit`; `None` for the integrating script's own.

    Raises:
        SchemaError: `item` is not an item of `model`.
    """
    return require(items(model).get(item), "item", item).unit


def declared_unit(declaration: Item | SupplySystem | Conductor | GroupSheet | Boundary) -> Id[Unit] | None:
    """The unit a record declares itself in (`Item`, `SupplySystem`, `Conductor`, a sheet, a boundary); `None` for none."""
    return declaration.unit


def written_units(model: Model, hint: GroupSheet) -> list[Id[Unit]]:
    """The unit `hint` was written in, then each unit above it; empty for the design itself."""
    return [] if (unit := declared_unit(hint)) is None else list(parent_chain(lambda u: unit_parent(model, u), unit))
