"""Harness cable queries: a harness's cables, the top-level cables and cable list.

See derive-queries-structure.md.

Decision 0027; all built on the same per-cable facts and end discovery.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING, cast

from fransys_model.derive.facade_reads import mpn_text
from fransys_model.derive.facts.item_of_port import item_of_port
from fransys_model.derive.facts.item_predicates import cable_items
from fransys_model.derive.facts.roles import function_role
from fransys_model.derive.facts.units import cable_children, in_reading
from fransys_model.kernel import DIGEST_CACHE_SIZE, Id, Model, SchemaError, digest_cached
from fransys_model.vocab.facets.cable import CableFacet, CableProductFacet
from fransys_model.vocab.tables import (
    facets_of,
    functions,
    items,
    parts,
    terminals,
)
from fransys_model.vocab.tables import units as units_table
lazy from fransys_model.vocab.core import Item, Unit
lazy from fransys_model.vocab.document import Document

from .cable_cores import cable_rows
from .cable_end_rank import cable_end_owner, cable_end_rank
from .core_pairs import cable_pairs
from .designation import (
    end_outside_nested_unit,
    port_marking,
    printed_designation,
    unit_list_context,
)
from .designation_connector import prints_connector_label
from .designation_label import own_label
from .document_reading import reading_unit
from .facts.cores import conductor_count
from .facts.house_settings import word
from .left_out import left_out
from .lookups import connector_facets, require, terminal_strip
from .memo import Memo
from .open_cores import open_core_rows
from .order import natural_key
from .order_ladder import ladder_key
from .rows import CableListRow, ContentsRow, HarnessCable, HarnessCore, HarnessEnd, HarnessPin
from .texts.context import PrintContext
from .texts.core_text import quantity_text
from .texts.end_text import LIST_END, end_designation, end_text
from .wire_list import wire_labels

if TYPE_CHECKING:
    from collections.abc import Iterable

    from fransys_model.vocab.aspects import AspectNode
    from fransys_model.vocab.connectivity import Conductor
    from fransys_model.vocab.core import Terminal
    from fransys_model.vocab.facets.connector import ConnectorFacet
    from fransys_model.vocab.templates import FunctionTemplate, Part

    from .rows import CableRow


def _cores(rows: tuple[CableRow, ...], labels: frozendict[Id[Conductor], str | None]) -> tuple[HarnessCore, ...]:
    return tuple(
        HarnessCore(
            conductor=row.conductor,
            index=row.index,
            colour=row.colour,
            label=labels.get(row.conductor),
            end_a=row.end_a,
            end_a_designation=row.end_a_designation,
            end_b=row.end_b,
            end_b_designation=row.end_b_designation,
        )
        for row in rows
    )


def _pin_marking(model: Model, port: Id[Terminal]) -> str:
    """The label of one landed pin: a terminal's own designation, or its port's marking.

    A terminal with a parent is marked by its bare `group:index`, never dashed or strip-prefixed.
    Any other port prints as a list end (`port_marking`).
    """
    owner = item_of_port(model, port)
    if terminal_strip(model, owner) is not None:
        return own_label(model, owner)
    return port_marking(model, port, list_end=True)


def _end(model: Model, item: Id[Item], landed: list[Id[Terminal]], facts: _Facts) -> HarnessEnd:
    """The end at `item`: its connector, when a core lands on one, and the pins landed on.

    `designation` is `end_designation`'s reading: absolute, or the unit's drawing.
    An end outside the unit blanks every fact: `connector`, `style`, `pincount`, `gender`, `mpn`.
    """
    shapes = facts.shapes
    outside = end_outside_nested_unit(model, item, facts.unit)
    all_functions = functions(model)
    landed_on = {terminals(model)[port].function for port in landed}
    # The smallest function id when several qualify: the facet lookup `connector_rows` uses.
    connector = min(
        (
            function
            for function in landed_on
            if function_role(model, function).pin_group and all_functions[function].template in shapes and prints_connector_label(model, function)
        ),
        default=None,
    )
    template = None if connector is None else all_functions[connector].template
    shape = None if template is None else shapes.get(template)
    part_id = items(model)[item].part
    return HarnessEnd(
        item=item,
        designation=end_designation(model, item, PrintContext(reading=facts.unit, location=facts.context)),
        connector=None if outside else connector,
        style=None if outside or shape is None else shape.style,
        pincount=None if outside or shape is None else shape.connector.poles,
        gender=None if outside or shape is None else shape.connector.gender,
        mpn=None if outside or part_id is None else parts(model)[part_id].mpn,
        pins=tuple(
            HarnessPin(port=port, marking="" if outside else _pin_marking(model, port)) for port in sorted(landed, key=lambda p: ladder_key(model, p))
        ),
    )


def _ends(model: Model, cores: tuple[HarnessCore, ...], facts: _Facts) -> tuple[HarnessEnd, ...]:
    landed: dict[Id[Item], set[Id[Terminal]]] = {}
    for core in cores:
        for port in (core.end_a, core.end_b):
            node = cable_end_owner(model, item_of_port(model, port))
            landed.setdefault(node, set()).add(port)
    ends = [_end(model, item, list(found), facts) for item, found in landed.items()]
    return tuple(sorted(ends, key=lambda end: cable_end_rank(model, end.item)))


@dataclass(frozen=True, slots=True)
class _Facts:
    """What a cable's own facts are read from, looked up once per query.

    `unit` is the unit whose document the query is for (`None`: absolute).
    `context` is the location its ends print against, or `None`.
    """

    lengths: dict[Id[Item], int | None]
    products: dict[Id[Part], CableProductFacet]
    labels: frozendict[Id[Conductor], str | None]
    shapes: frozendict[Id[FunctionTemplate], ConnectorFacet]
    all_parts: frozendict[Id[Part], Part]
    unit: Id[Unit] | None
    context: Id[AspectNode] | None


def _cross_sections(model: Model, product: CableProductFacet | None) -> tuple[str, str]:
    """The list's and the part line's cross_section text (R2541, R2547); the `[words]` "unknown" is read only for a stated unknown."""
    cross_section = None if product is None else product.cross_section_mm2
    unknown = word(model, "unknown") if product is not None and cross_section is None else ""
    return quantity_text(cross_section, unknown=unknown), quantity_text(cross_section, "mm²", unknown=unknown)


def _cable_facts(model: Model, cable: Id[Item], facts: _Facts) -> HarnessCable:
    """`cable`'s own `HarnessCable`: product facts, cores and ends, shared by every cable query.

    Absolute unless `facts.unit` is set (`_facts_of`): then the cable's designation, its cores'
    end texts and its ends are that unit's own reading (decision model-0090).
    """
    part_id = items(model)[cable].part
    part = None if part_id is None else facts.all_parts[part_id]
    product = None if part_id is None else facts.products.get(part_id)
    cores = _cores(cable_rows(model, cable, unit=facts.unit), facts.labels)
    cross_sections = _cross_sections(model, product)
    return HarnessCable(
        cable=cable,
        designation=printed_designation(model, cable, unit=facts.unit),
        mpn=None if part is None else part.mpn,
        description=None if part is None else part.description,
        core_count=None if product is None else conductor_count(product),
        cross_section=cross_sections[0],
        part_cross_section=cross_sections[1],
        shielded=None if product is None else product.shielded,
        length_mm=facts.lengths.get(cable),
        cores=cores,
        ends=_ends(model, cores, facts),
        open_cores=open_core_rows(model, cable, unit=facts.unit),
    )


@Memo
def _facts_of(model: Model, unit: Id[Unit] | None = None) -> _Facts:
    """Every lookup a cable's own facts are read from, built once for the whole query.

    `unit` makes the query the unit document's own (decision model-0090); `None` is absolute.
    """
    return _Facts(
        lengths={facet.subject: facet.length_mm for facet in facets_of(model, CableFacet).values()},
        products={facet.subject: facet for facet in facets_of(model, CableProductFacet).values()},
        labels=wire_labels(model),
        shapes=connector_facets(model),
        all_parts=parts(model),
        unit=unit,
        context=unit_list_context(model, unit, None),
    )


def _cable_ids_of_unit(model: Model, unit: Id[Unit] | None) -> set[Id[Item]]:
    """Every cable item (`is_cable`) whose own `Item.unit` is `unit` (`None`: no unit at all).

    The one selection rule behind `top_level_cables`, `cable_list_rows` and `unit_cables`.
    """
    return {cable for cable, own in _cable_units(model).items() if own == unit}


def _cable_units(model: Model) -> dict[Id[Item], Id[Unit] | None]:
    """Every cable item (`is_cable`) with its own `Item.unit`."""
    all_items = items(model)
    return {item: all_items[item].unit for item in cable_items(model)}


def _top_level_cable_ids(model: Model) -> set[Id[Item]]:
    """Every cable item (`is_cable`) with no unit (the "cable drawings" rule).

    Shared by `top_level_cables` and `cable_list_rows` so the two can never disagree about
    which cables are top-level. A cable is `is_cable`'s own (decision model-0108).
    """
    return _cable_ids_of_unit(model, None)


def _by_designation[T: (HarnessCable, CableListRow)](model: Model, found: Iterable[T]) -> tuple[T, ...]:
    """`found` in the one cable order: `(natural designation, authoring key)`."""
    return tuple(sorted(found, key=lambda one: (natural_key(one.designation), ladder_key(model, one.cable))))


def _sorted_cables(model: Model, cables: set[Id[Item]], unit: Id[Unit] | None = None) -> tuple[HarnessCable, ...]:
    """`cables` built by `_cable_facts`, sorted by `(designation, authoring key)`, `harness_cables`' order.

    `unit` is `_facts_of`'s: the unit whose own document reads them, `None` for the absolute text.
    """
    facts = _facts_of(model, unit)
    found = [_cable_facts(model, cable, facts) for cable in cables]
    return _by_designation(model, found)


def cable_title(cable: HarnessCable) -> str:
    """The cable's printed title: its designation, then its MPN when it has one.

    Args:
        cable: The cable's own row to render.

    Returns:
        The designation, a space, and the MPN when `cable.mpn` is set; the designation alone
        otherwise.
    """
    return f"{cable.designation} {mpn_text(cable.mpn)}".strip()


def harness_cables(model: Model, harness: Id[Item]) -> tuple[HarnessCable, ...]:
    """One `HarnessCable` per child of `harness` that is a cable (`is_cable`).

    Cores are `cable_rows`' own. Ends are one per item a core lands on, in `cable_end_rank` order
    (a unit member first); a terminal's end is its strip. A non-cable child is left out.

    Args:
        model: The frozen model to read.
        harness: The item whose cable children to list.

    Returns:
        The cable children's `HarnessCable`s, sorted by `(designation, authoring key)`.

    Raises:
        SchemaError: `harness` is not an item, or a cable or core end has no designation.
    """
    require(items(model).get(harness), "item", harness)
    facts = _facts_of(model)
    found = [_cable_facts(model, child, facts) for child in cable_children(model, harness)]
    return _by_designation(model, found)


def top_level_cables(model: Model) -> tuple[HarnessCable, ...]:
    """Every cable item with no unit, harness cables included, as `HarnessCable`.

    Selected as `cable_list_rows` selects (`_top_level_cable_ids`): every cable item
    (`is_cable`) with `unit=None`, a cable inside a harness included. Built by
    `_cable_facts`, as in `harness_cables`. Sorted by `(designation, id)`.

    Args:
        model: The frozen model to read.

    Returns:
        Every top-level cable (`unit=None`), sorted by `(designation, authoring key)`.

    Raises:
        SchemaError: a cable, or an item one of its cores lands on, has no designation.
    """
    return _sorted_cables(model, _top_level_cable_ids(model))


def unit_cables(model: Model, unit: Id[Unit]) -> tuple[HarnessCable, ...]:
    """Every cable item that belongs to `unit` itself, as `HarnessCable`.

    Cables whose own `Item.unit` is `unit`, not a nested unit's, read unit-relative:
    an end outside a NESTED `unit` has `designation == ""`.

    Args:
        model: The frozen model to read.
        unit: The unit whose own cables to list.

    Returns:
        Every cable whose `Item.unit` is `unit`, sorted by `(designation, authoring key)`.

    Raises:
        SchemaError: `unit` is not a unit, or a cable or core end has no designation.
    """
    require(units_table(model).get(unit), "unit", unit)
    return _sorted_cables(model, _cable_ids_of_unit(model, unit), unit)


def reading_cables(model: Model, reading: Id[Unit] | Id[Document] | None) -> tuple[HarnessCable, ...]:
    """The cables one reading draws: a unit's own, else the top-level ones less what a keep document leaves out.

    The one home of that choice, so no output or layout step repeats it.
    """
    unit = reading_unit(model, reading)
    if unit is not None:
        return unit_cables(model, unit)
    dropped = frozenset() if reading is None else left_out(model, cast("Id[Document]", reading)).cables
    return tuple(cable for cable in top_level_cables(model) if cable.cable not in dropped)


@digest_cached(DIGEST_CACHE_SIZE)
def all_cables(model: Model) -> tuple[HarnessCable, ...]:
    """Every cable item whose ends can all be rendered, whatever its harness or unit.

    A cable with an end that has no designation yet is left out, not raised on.
    Sorted by `(designation, id)`, `harness_cables`' own order.
    """
    return _readable_cables(model, ((cable, None) for cable in _all_cable_ids(model)))


@digest_cached(DIGEST_CACHE_SIZE)
def all_unit_cables(model: Model) -> tuple[HarnessCable, ...]:
    """Every unit-owned cable `all_cables` finds, read as its own unit's document reads it.

    Built with that unit's facts, so its ends are what `unit_cables` draws; no-unit cables are out.
    Unreadable cables are left out, the order is `all_cables`', each unit's facts are built once.
    """
    all_items = items(model)
    return _readable_cables(
        model,
        ((cable, all_items[cable].unit) for cable in _all_cable_ids(model) if in_reading(model, cable, None)),
    )


def _all_cable_ids(model: Model) -> set[Id[Item]]:
    return set(cable_items(model))


def _readable_cables(model: Model, readings: Iterable[tuple[Id[Item], Id[Unit] | None]]) -> tuple[HarnessCable, ...]:
    """Each `(cable, unit)` built by `_cable_facts` with `unit`'s facts, unreadable ones left out.

    The tolerant walk of `all_cables` and `all_unit_cables`: a `SchemaError` (a missing
    designation) leaves that cable out. One `_Facts` per distinct `unit`, built when first needed.
    """
    facts_by_unit: dict[Id[Unit] | None, _Facts] = {}
    found = []
    for cable, unit in readings:
        if unit not in facts_by_unit:
            facts_by_unit[unit] = _facts_of(model, unit)
        try:
            found.append(_cable_facts(model, cable, facts_by_unit[unit]))
        except SchemaError:
            continue
    return _by_designation(model, found)


def _list_end(model: Model, end: HarnessEnd, ctx: PrintContext) -> str:
    return end_text(model, end.item, LIST_END, ctx, end.connector)


def _list_row(model: Model, cable: Id[Item], facts: _Facts) -> CableListRow:
    """The cable's `CableListRow`, read with `facts`."""
    cable_facts = _cable_facts(model, cable, facts)
    kept = cable_facts.ends
    ctx = PrintContext(reading=facts.unit, location=facts.context)
    return CableListRow(
        cable=cable,
        designation=cable_facts.designation,
        mpn=cable_facts.mpn,
        description=cable_facts.description,
        core_count=cable_facts.core_count,
        cross_section=cable_facts.cross_section,
        length_mm=cable_facts.length_mm,
        from_label=_list_end(model, kept[0], ctx) if kept else "",
        to_label=", ".join(_list_end(model, end, ctx) for end in kept[1:]),
        pairs=len(cable_pairs(model, cable)) or None,
    )


def cable_list_rows(model: Model, *, unit: Id[Unit] | None = None) -> tuple[CableListRow, ...]:
    """One `CableListRow` per cable of one reading: `unit`'s own, or the top-level ones.

    `unit=None`: every cable item (`is_cable`) with no unit, harness cables included. A unit: the
    cables whose own `Item.unit` is `unit`, read with its facts. Rows sort by `(designation, authoring key)`.
    `from_label` is the first end's `designation`; `to_label` the others', joined by ", ".

    Args:
        model: The frozen model to read.
        unit: The unit whose own cables to list; `None` is the top-level ones.

    Raises:
        SchemaError: `unit` is no unit, or an item has no designation.
    """
    if unit is not None:
        require(units_table(model).get(unit), "unit", unit)
    facts = _facts_of(model, unit)
    return _by_designation(model, (_list_row(model, cable, facts) for cable in _cable_ids_of_unit(model, unit)))


def cable_list_rows_of(model: Model, cables: set[Id[Item]]) -> tuple[CableListRow, ...]:
    """The `CableListRow`s of exactly `cables`, each read in its own unit, in list order."""
    units = _cable_units(model)
    facts_by_unit: dict[Id[Unit] | None, _Facts] = {}
    rows = []
    for cable in cables:
        unit = units[cable]
        if unit not in facts_by_unit:
            facts_by_unit[unit] = _facts_of(model, unit)
        rows.append(_list_row(model, cable, facts_by_unit[unit]))
    return _by_designation(model, rows)


def contents_rows(cables: tuple[HarnessCable, ...]) -> tuple[ContentsRow, ...]:
    """One `ContentsRow` per cable, in the order given.

    Pure reshaping of `HarnessCable`s a caller already built (`harness_cables_for`,
    `top_level_cables`, `unit_cables`): no `Model` parameter, no re-sort -- the caller's own
    order, already sorted where it needs to be, is kept. `ends` is every end's `designation`,
    blanks dropped, joined by an en dash (moved here verbatim from pdf's own
    copy).

    Args:
        cables: The `HarnessCable`s to reshape, in the order to keep.

    Returns:
        One `ContentsRow` per cable, same order, same length.
    """
    return tuple(
        ContentsRow(
            cable=cable.cable,
            designation=cable.designation,
            mpn=cable.mpn,
            description=cable.description,
            core_count=cable.core_count,
            cross_section=cable.cross_section,
            length_mm=cable.length_mm,
            # Text, not a tuple: `cell_text` would join a tuple with `CELL_SEPARATOR` (`"; "`),
            # not the en dash this column needs.
            ends=" \N{EN DASH} ".join(end.designation for end in cable.ends if end.designation),
        )
        for cable in cables
    )
