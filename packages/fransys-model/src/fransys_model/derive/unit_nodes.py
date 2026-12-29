"""The aspect nodes that are each unit's own, for every unit of a model in one pass (model-0067).

`own_nodes` (below) reads this. The rule is stated there; here it is computed
once per model, cached by digest, instead of once per unit over every item.
"""

import dataclasses
lazy from collections.abc import Iterator
lazy from typing import Any

from fransys_model.derive.facts.item_of_port import item_of_port
from fransys_model.derive.facts.item_predicates import cable_items
from fransys_model.derive.facts.unit_index import item_unit, unit_index
from fransys_model.derive.facts.units import in_reading, is_harness, item_chain, units
from fransys_model.derive.indexes import build_indexes
from fransys_model.derive.lookups import effective_placement, require
from fransys_model.kernel import DIGEST_CACHE_SIZE, digest_cached, evolve, parent_chain
from fransys_model.layout import Membership, layout_of
from fransys_model.refdef import Aspect
from fransys_model.vocab.designation_scheme import DESIGNATION_SCHEME
from fransys_model.vocab.tables import aspect_nodes, conductors, items, nodes, placements
from fransys_model.vocab.tables import units as units_table
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab.aspects import AspectNode
lazy from fransys_model.vocab.core import Item, Terminal, Unit


@dataclasses.dataclass(frozen=True, slots=True)
class UnitNodes:
    """Every unit's own aspect nodes, by unit id; a unit with none maps to the empty set."""

    own: frozendict[Id[Unit], frozenset[Id[AspectNode]]]


def chain_up(nodes: frozendict[Id[AspectNode], AspectNode], node_id: Id[AspectNode] | None) -> Iterator[Id[AspectNode]]:
    """`node_id` and each ancestor above it, leaf first; a parent cycle ends the walk."""
    return parent_chain(lambda node: nodes[node].parent, node_id)


def common_node(chains: list[list[Id[AspectNode]]]) -> Id[AspectNode] | None:
    """The deepest node every root-first chain passes through, `None` with none shared."""
    if not chains:
        return None
    common = chains[0]
    for chain in chains[1:]:
        shared = 0
        for own, other in zip(common, chain, strict=False):
            if own != other:
                break
            shared += 1
        common = common[:shared]
    return common[-1] if common else None


def outside_unit(model: Model, item: Id[Item], unit: Id[Unit] | None) -> bool:
    """Whether a list for `unit` names `item` from outside it; `unit=None` has no outside."""
    return unit is not None and not in_reading(model, item, unit)


def stub_place(model: Model, near: Id[Terminal], page_unit: Id[Unit] | None = None) -> Id[AspectNode] | None:
    """The place an off stub at `near` states: its item's, or `None` for an item in a unit on a page of a unit.

    A replica on a unit-less page states its place.
    """
    owner = item_of_port(model, near)
    return None if item_unit(model, owner) and page_unit else effective_placement(model, owner, Aspect.LOCATION)


def end_context(
    model: Model,
    item: Id[Item],
    node: Id[AspectNode] | None,
    context: Id[AspectNode] | None,
    unit: Id[Unit] | None,
) -> Id[AspectNode] | None:
    """`context`, or `None` (the whole path) for the end of `item` at `node` in a `unit` list.

    With a unit, an end inside `unit_subtree(unit)` prints short below `context`; an end outside
    it prints its whole path, even at the unit's location (model-0143: a unit knows only below).
    """
    if outside_unit(model, item, unit):
        return None
    if unit is None:
        return context
    return context if context in chain_up(aspect_nodes(model), node) else None


def _reached(model: Model, containing: frozendict[Id[Unit], frozenset[Id[Unit]]]) -> dict[Aspect, dict[Id[AspectNode], frozenset[Id[Unit]]]]:
    """Per aspect and node, the units every non-cable item reaching the node belongs to.

    An item reaches a node when the node is on the chain up from its `effective_placement`.
    An item in no unit empties the node's set; in the function aspect it is left out instead.
    """
    nodes = aspect_nodes(model)
    cables = set(cable_items(model))
    reached: dict[Aspect, dict[Id[AspectNode], frozenset[Id[Unit]]]] = {a: {} for a in DESIGNATION_SCHEME.reference_aspects}
    for item in items(model).values():
        if any(node in cables or is_harness(model, node) for node in item_chain(model, item.id)):
            continue
        unit = item_unit(model, item.id)
        member_of = frozenset() if unit is None else containing.get(unit, frozenset())
        for aspect, table in reached.items():
            if aspect is Aspect.FUNCTION and unit is None:
                continue
            for node_id in chain_up(nodes, effective_placement(model, item.id, aspect)):
                prior = table.get(node_id)
                table[node_id] = member_of if prior is None else prior & member_of
    return reached


@digest_cached(DIGEST_CACHE_SIZE)
def _unit_nodes(model: Model) -> UnitNodes:
    """Compute `UnitNodes` in one pass over the items: `u` owns each node whose set holds `u`.

    `chain_up` follows `parent` across aspects: a node whose child is in another aspect is in both.
    The unit must hold it in both (an `ASPECT_CROSS_PARENT` model, `freeze` accepts it).
    """
    holders_by_node: dict[Id[AspectNode], frozenset[Id[Unit]]] = {}
    for table in _reached(model, unit_index(model).containing).values():
        for node_id, holders in table.items():
            prior = holders_by_node.get(node_id)
            holders_by_node[node_id] = holders if prior is None else prior & holders
    grouped: dict[Id[Unit], set[Id[AspectNode]]] = {unit: set() for unit in units(model)}
    for node_id, holders in holders_by_node.items():
        for unit in holders:
            grouped[unit].add(node_id)
    return UnitNodes(own=frozendict({unit: frozenset(found) for unit, found in grouped.items()}))


def authored_under(model: Model, unit: Id[Unit] | None, key: tuple[str, ...]) -> bool:
    """Whether a record authored at `key` sits under `unit`'s scope (its tag path); every key does for no unit.

    The one scope rule of a unit's own authored records: a parent's placement or net on its ports is not its own (R2613).
    """
    scope = () if unit is None else units_table(model)[unit].key[:-1]
    return key[: len(scope)] == scope


@digest_cached(DIGEST_CACHE_SIZE)
def _own_records(model: Model) -> frozendict[Id[Unit], Model]:
    """Each unit's `model` without the placements, nets and wires a parent authored on it."""
    projected = {}
    for unit in units(model):
        foreign = {n.id for n in aspect_nodes(model).values() if not authored_under(model, unit, n.key)}
        gone: set[Id[Any]] = {p.id for p in placements(model).values() if p.node in foreign}
        gone |= {r.id for table in (nodes(model), conductors(model)) for r in table.values() if not authored_under(model, unit, r.key)}
        gone |= {facet for record in gone for facet in build_indexes(model).facets_by_subject.get(record, ())}
        # a membership is the one layout record that names a wire
        gone |= {m.id for m in layout_of(model, Membership).values() if m.conductor in gone}
        projected[unit] = evolve(model, remove=gone) if gone else model
    return frozendict(projected)


def own_records(model: Model, unit: Id[Unit] | None) -> Model:
    """`unit`'s own authored records: what its listing reads, so a parent cannot move it (KI-1126)."""
    return model if unit is None else _own_records(model)[unit]


def own_nodes_by_unit(model: Model) -> frozendict[Id[Unit], frozenset[Id[AspectNode]]]:
    """Every unit's own aspect nodes, built once per model (the rule is `own_nodes`').

    Cached on `model.digest`, holding the last few results: equal digests return the identical
    mapping. An unknown unit is not a key; ask through `own_nodes`, which refuses it.
    """
    return _unit_nodes(model).own


def own_nodes(model: Model, unit: Id[Unit]) -> frozenset[Id[AspectNode]]:
    """The aspect nodes that are `unit`'s own.

    Location node: every item at or below it is in `unit`'s subtree (cables and harnesses ignored).
    Function node: a unit item sits at or below it and no item of another unit does.

    Args:
        model: The frozen model to read.
        unit: The unit whose own nodes to find.

    Returns:
        The set of aspect node ids that are `unit`'s own.

    Raises:
        SchemaError: `unit` is not a unit of `model`.
    """
    require(units_table(model).get(unit), "unit", unit)
    return own_nodes_by_unit(model)[unit]
