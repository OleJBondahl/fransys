"""A document's scope: the one reader of what a `Document` selects from its model (model-0268).

The unit and location branches live here once; the pdf lists and drawings read the fields and rows.
"""

from dataclasses import replace
from itertools import product

from fransys_model.vocab.enums import PageKind
from fransys_model.vocab.tables import conductors, documents, functions, items, terminals, units
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.layout import DrawingSet
lazy from fransys_model.vocab.connectivity import Conductor
lazy from fransys_model.vocab.core import Function, Item, Unit
lazy from fransys_model.vocab.document import Document

from .bom import bom_lines
from .cable_drawing import cable_subject, drawn_blocks
from .connectors import connector_items, unit_connector_items
from .designation import is_own_unit_root
from .designation_list import listed_rows
from .document_reading import document_reading
from .document_sets import printed_by_release, printing_document, set_printers
from .document_undrawn import undrawn_items
from .document_unit import record_unit
from .drawn_wires import wire_harness_subjects
from .facts.conductor_unit import conductor_unit
from .facts.item_predicates import cable_items
from .facts.junctions import junction_at
from .facts.system_document import is_system_document
from .facts.unit_index import item_unit, unit_index
from .facts.units import item_chain
from .function_scopes import function_scopes, inner_wires
from .harness import all_cables, reading_cables
from .lookups import unit_chain
from .memo import Memo
from .order import in_designation_order
from .page_presets import document_page_kinds
from .plc_tables import plc_tables
from .report_scope import terminal_strips, unit_strips
from .rows_document import DocumentScope
from .structure import items_at
from .wire_list import wire_rows
lazy from .rows import BomLine, DesignationRow, HarnessCable, WireRow
lazy from .rows_plc import PlcTable

__all__ = ["document_bom_lines", "document_designation_rows", "document_plc_tables", "document_scope", "document_wire_rows"]


def _cables(model: Model, reading: tuple[Id[Unit] | None, ...], named: set[Id[Item]]) -> tuple[HarnessCable, ...]:
    """The drawings' cables: the named ones, else the system's top-level or a unit's own, else none."""
    if named:
        return tuple(c for c in all_cables(model) if not named.isdisjoint((c.cable, cable_subject(model, c.cable))))
    return reading_cables(model, reading[0]) if reading else ()


def _harnesses(model: Model, reading: tuple[Id[Unit] | None, ...], named: set[Id[Item]]) -> tuple[Id[Item], ...]:
    """The wired harnesses: the named ones, else the system's or a unit's own, else none."""
    wired = set(wire_harness_subjects(model))
    own = (s for unit, s in drawn_blocks(model) if s in wired and (s in named if named else reading == (unit,) == (item_unit(model, s),)))
    return tuple(dict.fromkeys(own))


def _strips(model: Model, unit: Id[Unit] | None, held: set[Id[Item]]) -> tuple[Id[Item], ...]:
    """A unit's own strips, never a nested unit's, else those `held`: the document covers them."""
    if unit is not None:
        return unit_strips(model, unit)
    return tuple(strip for strip in terminal_strips(model) if strip in held)


def _connector_items(model: Model, unit: Id[Unit] | None, held: set[Id[Item]]) -> tuple[Id[Item], ...]:
    """A unit's own connector items, else those `held`: the document covers them."""
    if unit is not None:
        return unit_connector_items(model, unit)
    return tuple(item for item in connector_items(model) if item in held)


def unowned(model: Model, among: tuple[Id[Item], ...]) -> tuple[Id[Item], ...]:
    """The items of `among` no unit owns: the top-level ones."""
    return tuple(item for item in among if item_unit(model, item) is None)


def _drawing_sets(model: Model, document: Document) -> tuple[Id[DrawingSet], ...]:
    """The drawing sets `document` prints, by set id: the one printer of each set (R331)."""
    return tuple(s for s, printer in set_printers(model).items() if printer == document.id)


def _document_scope(model: Model, document: Document) -> DocumentScope:
    """What `document` selects from `model`: its unit, cables, harnesses, BOM scope and lists."""
    unit = record_unit(model, document)
    reading = document_reading(model, document.id)
    named = set(document.items)
    cables = _cables(model, reading, named)
    harnesses = _harnesses(model, reading, named)
    undrawn = undrawn_items(model, document, unit, harnesses)
    held, here, wires = _listed_at(model, document, undrawn)
    top = reading == (None,)
    own = set(unowned(model, tuple(items(model)))) if top else set()
    listed = set(held) - set(undrawn)
    carriers = {carrier for c in wires if (carrier := conductors(model)[c].carrier) is not None} - set(undrawn)
    listed_cables = (listed & cable_items(model)) | carriers | {cable.cable for cable in cables}
    return DocumentScope(
        unit=unit,
        cables=cables,
        harnesses=harnesses,
        bom_location=document.location,
        bom_without=undrawn,
        top_level=top,
        strips=_strips(model, unit, set(held) | own),
        connector_items=_connector_items(model, unit, listed | own),
        drawing_sets=_drawing_sets(model, document),
        held=held,
        here=here,
        wires=wires,
        listed_cables=in_designation_order(model, listed_cables),
    )


def _scope_of(model: Model, document: Id[Document]) -> DocumentScope:
    """What the document `document` (its id) selects from `model`: see `_document_scope`."""
    return _document_scope(model, documents(model)[document])


document_scope = Memo(_scope_of)


def document_bom_lines(model: Model, document: Id[Document]) -> tuple[BomLine, ...]:
    """The BOM lines of `document`: its `bom_scope` less the harness items it does not draw.

    `document` is the document's id.
    """
    scope = document_scope(model, document)
    return bom_lines(model, scope=scope.bom_scope, without=scope.bom_without)


def _listed_at(
    model: Model, document: Document, undrawn: tuple[Id[Item], ...]
) -> tuple[tuple[Id[Item], ...], tuple[Id[Function], ...], tuple[Id[Conductor], ...]]:
    """What a location or group document's lists cover (LIST): what its drawing pages draw, less the `undrawn` items, a unit a black box.

    One that prints no drawing page covers what stands at its subject.
    """
    place = document.location
    if place is None:
        return (), (), ()
    table = functions(model)
    here = [f for f in table if any(at == place for _, at in function_scopes(model, f))]
    if here and printing_document(model, None, place) == document.id and PageKind.SCHEMATIC in document_page_kinds(model, document.id):
        out = set(undrawn)
        here = [f for f in here if table[f].item not in out]
        held = {one for f in here for one in item_chain(model, table[f].item)}
        inner = {frozenset(pair) for group in inner_wires(model, None) for pair in product(group, repeat=2)}
    else:
        held, inner = set(items_at(model, place)), set()
        here = [f for f in table if table[f].item in held]
    own = set(here)
    touching = (c for c in conductors(model).values() if any(terminals(model)[port].function in own for port in (c.a, c.b)))
    return (
        tuple(i for i in items(model) if i in held),
        tuple(here),
        tuple(c.id for c in touching if frozenset(junction_at(model, port) for port in (c.a, c.b)) not in inner),
    )


def _left_out(model: Model, document: Id[Document]) -> set[Id[Unit]]:
    """The units a system document's lists leave out (LIST): each has its own document, or its release prints it; else none."""
    if not is_system_document(model, document):
        return set()
    own = {record_unit(model, record) for record in documents(model).values()}
    return {unit for unit in units(model) if unit in own or printed_by_release(model, unit)}


def listed_conductors(model: Model, document: Id[Document]) -> set[Id[Conductor]]:
    """The conductors the lists of `document` may name (LIST): a location's cover, else all but what a left-out unit holds."""
    if documents(model)[document].location is not None:
        return set(document_scope(model, document).wires)
    out = _left_out(model, document)
    return {c.id for c in conductors(model).values() if conductor_unit(model, c) not in out}


def document_wire_rows(model: Model, document: Id[Document]) -> tuple[WireRow, ...]:
    """The wire-label list's rows (LIST): the `wire_rows` of the document's unit among its `listed_conductors`."""
    record = documents(model)[document]
    listed = listed_conductors(model, document)
    return tuple(row for row in wire_rows(model, unit=record_unit(model, record), context=record.location) if row.conductor in listed)


def document_designation_rows(model: Model, document: Id[Document]) -> tuple[DesignationRow, ...]:
    """The designation list's rows (LIST): a location document's are those `_listed_at` covers, any other's those of its unit.

    Listed: a covered item, the carrier of a covered conductor, and every item above either.
    """
    record = documents(model)[document]
    unit = record_unit(model, record)
    if record.location is None:
        out = _left_out(model, document)
        own = unit_index(model).own_items
        boxes = [u for u in out if not out.intersection(unit_chain(model, u)[1:]) and not any(is_own_unit_root(model, i, u) for i in own.get(u, ()))]
        return tuple(
            r
            for r in listed_rows(model, unit=unit, boxes=boxes)
            if (i := r.item) is None or (u := item_unit(model, i)) not in out or is_own_unit_root(model, i, u)
        )
    rows = listed_rows(model, unit=unit)
    scope = document_scope(model, document)
    found = [*scope.held, *(carrier for c in scope.wires if (carrier := conductors(model)[c].carrier) is not None)]
    held = {one for item in found for one in item_chain(model, item)}
    held.difference_update(scope.bom_without)  # pdf-0043: no harness on a location document
    return tuple(row for row in rows if row.item in held)


def document_plc_tables(model: Model, document: Id[Document]) -> tuple[PlcTable, ...]:
    """The PLC list's tables (LIST): a location document's keep the channels it covers, any other's are its unit's, less a left-out unit's."""
    record = documents(model)[document]
    tables = plc_tables(model, unit=record_unit(model, record), context=record.location)
    if record.location is None:
        out = _left_out(model, document)
        return tuple(table for table in tables if item_unit(model, table.item) not in out)
    here = set(document_scope(model, document).here)
    narrowed = (replace(table, rows=tuple(row for row in table.rows if row.channel in here)) for table in tables)
    return tuple(table for table in narrowed if table.rows)
