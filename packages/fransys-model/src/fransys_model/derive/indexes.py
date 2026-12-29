"""Derived lookup tables over a `Model` (design/derive.md)."""

import dataclasses
from typing import Any

from fransys_model.derive.facts.children import children_index
from fransys_model.derive.facts.mates import mate_pairs
from fransys_model.kernel import (
    DIGEST_CACHE_SIZE,
    Id,
    digest_cached,
    index_ids,
    namespace_of,
)
from fransys_model.vocab.tables import (
    HasTables,
    aspect_nodes,
    conductors,
    facet_subject,
    functions,
    items,
    nodes,
    placements,
    terminals,
)
lazy from fransys_model.vocab.aspects import AspectNode, Placement
lazy from fransys_model.vocab.connectivity import Conductor, Mate, Node
lazy from fransys_model.vocab.core import Function, Item, Terminal
lazy from fransys_model.vocab.templates import Part


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class Indexes:
    """Every lookup table `derive` needs more than once, built together off one `Model`.

    Each maps a record to the ids that refer to it, in `Id` order; `mates_by_port` instead maps
    a port to `(mate, far port)` pairs, in the mates table's order. A record nothing refers to
    has no entry, so read one with `.get(key, ())`. `facets_by_subject` holds facets of every
    kind, found through the `subject` field their kind declared.

    Not a `@value`: it is never nested in a record, and its tables are keyed by `Id`,
    outside the closed set `@value` enforces.

    Never stored in the model: call `build_indexes` again, or rely on
    its per-digest cache, rather than threading an `Indexes` value through a pass.
    """

    functions_by_item: frozendict[Id[Item], tuple[Id[Function], ...]]
    ports_by_function: frozendict[Id[Function], tuple[Id[Terminal], ...]]
    conductors_by_port: frozendict[Id[Terminal], tuple[Id[Conductor], ...]]
    nets_by_port: frozendict[Id[Terminal], tuple[Id[Node], ...]]
    items_by_part: frozendict[Id[Part], tuple[Id[Item], ...]]
    children_by_item: frozendict[Id[Item], tuple[Id[Item], ...]]
    facets_by_subject: frozendict[Id[Any], tuple[Id[Any], ...]]
    placements_by_item: frozendict[Id[Item], tuple[Id[Placement], ...]]
    nodes_by_parent: frozendict[Id[AspectNode], tuple[Id[AspectNode], ...]]
    mates_by_port: frozendict[Id[Terminal], tuple[tuple[Id[Mate], Id[Terminal]], ...]]


@digest_cached(DIGEST_CACHE_SIZE)
def build_indexes(model: HasTables) -> Indexes:
    """Build every index together off `model`.

    Cached on `model.digest`, holding the last few results: two calls with an equal digest
    return the identical `Indexes` object, so a caller never has to thread it through by hand.
    The digest ignores origins and aliases, which no index reads, and an `Indexes` holds only
    ids, so equal digests mean equal results. Identity is guaranteed within one thread.
    """
    mated: dict[Id[Terminal], list[tuple[Id[Mate], Id[Terminal]]]] = {}
    for mate, a, b in mate_pairs(model):
        mated.setdefault(a, []).append((mate, b))
        mated.setdefault(b, []).append((mate, a))
    return Indexes(
        functions_by_item=index_ids((f.item, f.id) for f in functions(model).values()),
        ports_by_function=index_ids((p.function, p.id) for p in terminals(model).values()),
        conductors_by_port=index_ids((end, c.id) for c in conductors(model).values() for end in (c.a, c.b)),
        nets_by_port=index_ids((port, n.id) for n in nodes(model).values() for port in n.ports),
        items_by_part=index_ids((i.part, i.id) for i in items(model).values() if i.part is not None),
        children_by_item=children_index(model),
        facets_by_subject=index_ids(
            (facet_subject(facet), facet.id) for kind, table in model.tables.items() if namespace_of(kind) == "facet" for facet in table.values()
        ),
        placements_by_item=index_ids((p.item, p.id) for p in placements(model).values()),
        nodes_by_parent=index_ids((n.parent, n.id) for n in aspect_nodes(model).values() if n.parent is not None),
        mates_by_port=frozendict({port: tuple(held) for port, held in mated.items()}),
    )
