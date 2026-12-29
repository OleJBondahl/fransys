"""A document's scope: the one reader of what a `Document` selects from its model (model-0268).

The unit and location branches live here once; the pdf lists and drawings read the fields and rows.
"""

from fransys_model.vocab.enums import PageKind
from fransys_model.vocab.tables import conductors, documents, functions, terminals
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.layout import DrawingSet
lazy from fransys_model.vocab.aspects import AspectNode
lazy from fransys_model.vocab.connectivity import Conductor
lazy from fransys_model.vocab.core import Function, Item, Unit
lazy from fransys_model.vocab.document import Document

from .bom import bom_lines
from .cable_drawing import drawn_blocks
from .connectors import connector_items, unit_connector_items
from .designation_list import designation_list
from .document_reading import document_reading, is_system_reading, reading_unit
from .document_sets import printing_document, set_printers
from .document_undrawn import undrawn_items
from .document_unit import record_unit
from .drawn_wires import wire_harness_subjects
from .facts.units import item_chain
from .function_scopes import function_scopes, inner_wires
from .harness import reading_cables
from .left_out import left_out
from .memo import Memo
from .page_presets import document_page_kinds
from .report_scope import terminal_strips, unit_strips
from .rows_document import DocumentScope
from .structure import items_at
from .wire_list import wire_rows
lazy from .rows import BomLine, DesignationRow, HarnessCable, WireRow

__all__ = ["document_bom_lines", "document_designation_rows", "document_scope", "document_wire_rows"]


def _cables(model: Model, reading: tuple[Id[Unit] | Id[Document] | None, ...]) -> tuple[HarnessCable, ...]:
    """The drawings' cables: the system's top-level, a unit's own, else none."""
    return reading_cables(model, reading[0]) if reading else ()


def _harnesses(model: Model, reading: tuple[Id[Unit] | Id[Document] | None, ...]) -> tuple[Id[Item], ...]:
    """The wired harnesses of the reading: the system's or a unit's own, else none."""
    if not reading:
        return ()
    unit, wired = reading_unit(model, reading[0]), set(wire_harness_subjects(model))
    return tuple(subject for block_unit, subject in drawn_blocks(model) if block_unit == unit and subject in wired)


def _at_location(model: Model, document: Document, found: tuple[Id[Item], ...]) -> tuple[Id[Item], ...]:
    """`found` kept to the items at the document's location, in `found`'s order."""
    if document.location is None:
        return ()
    at_location = set(items_at(model, document.location))
    return tuple(item for item in found if item in at_location)


def _strips(model: Model, document: Document, unit: Id[Unit] | None) -> tuple[Id[Item], ...]:
    """A unit's own strips, never a nested unit's, else the location's."""
    if unit is not None:
        return unit_strips(model, unit)
    return _at_location(model, document, terminal_strips(model))


def _connector_items(model: Model, document: Document, unit: Id[Unit] | None, undrawn: tuple[Id[Item], ...]) -> tuple[Id[Item], ...]:
    """A unit's own connector items, else the location's less the undrawn."""
    if unit is not None:
        return unit_connector_items(model, unit)
    left_out = set(undrawn)
    found = _at_location(model, document, connector_items(model))
    return tuple(item for item in found if item not in left_out)


def _drawing_sets(model: Model, document: Document) -> tuple[Id[DrawingSet], ...]:
    """The drawing sets `document` prints, by set id: the one printer of each set (R331)."""
    return tuple(s for s, printer in set_printers(model).items() if printer == document.id)


def _document_scope(model: Model, document: Document) -> DocumentScope:
    """What `document` selects from `model`: its unit, cables, harnesses, BOM scope and lists."""
    unit = record_unit(model, document)
    reading = document_reading(model, document.id)
    cables = _cables(model, reading)
    dropped = left_out(model, document.id)
    harnesses = tuple(item for item in _harnesses(model, reading) if item not in dropped.items)
    undrawn = undrawn_items(model, document, unit, harnesses)
    return DocumentScope(
        unit=unit,
        cables=cables,
        harnesses=harnesses,
        bom_location=document.location,
        bom_without=(*undrawn, *dropped.units, *dropped.items),
        top_level=bool(reading) and is_system_reading(model, reading[0]),
        strips=_strips(model, document, unit),
        connector_items=_connector_items(model, document, unit, undrawn),
        drawing_sets=_drawing_sets(model, document),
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


def _listed_at(model: Model, document: Document, place: Id[AspectNode]) -> tuple[set[Id[Item]], list[Id[Function]], set[Id[Conductor]]]:
    """What a location or group document's lists cover (LIST): what its drawing pages draw, less the `undrawn` items, a unit a black box.

    One that prints no drawing page covers what stands at its subject.
    """
    here = [f for f in functions(model) if any(at == place for _, at in function_scopes(model, f))]
    if here and printing_document(model, None, place) == document.id and PageKind.SCHEMATIC in document_page_kinds(model, document.id):
        held = {functions(model)[f].item for f in here}
        inner = {port for group in inner_wires(model, None) for port in group}
    else:
        held, inner = set(items_at(model, place)), set()
        here = [f for f, row in functions(model).items() if row.item in held]
    drawn = set(here)
    ends = {c.id for c in conductors(model).values() if c.a not in inner and any(terminals(model)[port].function in drawn for port in (c.a, c.b))}
    return held, here, ends


def document_wire_rows(model: Model, document: Id[Document]) -> tuple[WireRow, ...]:
    """The wire-label list's rows (LIST): a location document's are those `_listed_at` covers, any other's `wire_rows` of its unit."""
    record = documents(model)[document]
    rows = wire_rows(model, unit=record_unit(model, record), context=record.location)
    if record.location is None:
        return rows
    ends = _listed_at(model, record, record.location)[2]
    return tuple(row for row in rows if row.conductor in ends)


def document_designation_rows(model: Model, document: Id[Document]) -> tuple[DesignationRow, ...]:
    """The designation list's rows (LIST): a location document's are those `_listed_at` covers, any other's those of its unit.

    Listed: a covered item, the carrier of a covered conductor, and every item above either.
    """
    record = documents(model)[document]
    rows = designation_list(model, unit=record_unit(model, record))
    if record.location is None:
        return rows
    held_at, _, ends = _listed_at(model, record, record.location)
    found = [*held_at, *(carrier for c in ends if (carrier := conductors(model)[c].carrier) is not None)]
    held = {one for item in found for one in item_chain(model, item)}
    held.difference_update(document_scope(model, document).bom_without)  # pdf-0043: no harness on a location document
    return tuple(row for row in rows if row.item in held)
