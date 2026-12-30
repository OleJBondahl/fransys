"""The one document that prints each drawing set (R331): exactly one, never two.

Over units only (R361, R363): (1) a unit set prints on the nearest documented enclosing unit; (2) a
top-level set prints on the document whose subject is its own place, else on the documented unit
that feeds it (with neither, on the root's), else on the design root's document, the one with no subject whose pages hold a
SCHEMATIC (R1213); (3) else it has no printer and `check_unprinted_sets` reports it, unless the unit is
marked `from_release` (`printed_by_release`: its release prints it). A unit set never
takes the root's document (SYSTEM-UNIT-SETS). A set in a documented unit never takes a place document.
"""

from typing import cast

from fransys_model.layout import DrawingSet, layout_of
from fransys_model.vocab.enums import PageKind
from fransys_model.vocab.tables import documents, units
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab.aspects import AspectNode
lazy from fransys_model.vocab.core import Unit
lazy from fransys_model.vocab.document import Document

from .designation import unit_location
from .document_unit import record_unit
from .lookups import unit_chain
from .memo import Memo
from .page_presets import document_page_kinds

__all__ = [
    "named_across",
    "own_document",
    "printed_by_release",
    "printing_document",
    "set_context",
    "set_location",
    "set_printers",
    "set_unit",
    "subjects_claimed_twice",
    "unit_has_printer",
]


def named_across(home: Id[Document] | None, far: Id[Document] | None) -> bool:
    """False when one PDF prints the reading page and another the place: no position is named across PDFs."""
    return home is None or far is None or far == home


def set_unit(drawing_set: DrawingSet) -> Id[Unit] | None:
    """The unit `drawing_set` draws; none at the top level."""
    return drawing_set.unit


type ScopeKey = tuple[Id[Unit] | None, Id[AspectNode] | None]


def scope_context(key: ScopeKey) -> Id[Unit] | None:
    """The unit a set is drawn inside: the unit of an interior set, none for a set with a place, which draws the field.

    The unit of a key with a place is the set's document owner, not its context; a device is interior by membership.
    """
    return key[0] if key[1] is None else None


def set_context(drawing_set: DrawingSet) -> Id[Unit] | None:
    """The unit `drawing_set` is drawn inside: its record's unit for an interior set, none for a set with a place."""
    return scope_context((drawing_set.unit, drawing_set.location))


def set_location(model: Model, drawing_set: DrawingSet) -> Id[AspectNode] | None:
    """The location `drawing_set` draws: a unit's interior set states none and draws at the unit's own location."""
    unit = drawing_set.unit
    return unit_location(model, unit) if unit is not None and drawing_set.location is None else drawing_set.location


type _Subject = tuple[bool, Id[AspectNode] | Id[Unit] | None]


def _claims(model: Model) -> dict[_Subject, list[Id[Document]]]:
    """The documents of each subject in table order: a location (`True`), else a unit, else the root (unit `None`).

    The root's document is one with no subject at all whose pages hold a SCHEMATIC.
    """
    found: dict[_Subject, list[Id[Document]]] = {}
    for document in documents(model).values():
        if document.location is not None:
            subject: _Subject = (True, document.location)
        elif (unit := record_unit(model, document)) is not None:
            subject = (False, unit)
        elif PageKind.SCHEMATIC in document_page_kinds(model, document.id):
            subject = (False, None)
        else:
            continue
        found.setdefault(subject, []).append(document.id)
    return found


def subjects_claimed_twice(model: Model) -> tuple[tuple[Id[Document], ...], ...]:
    """The documents of each subject that more than one document claims; the first prints its sets, the rest none."""
    return tuple(tuple(claimed) for claimed in _claims(model).values() if len(claimed) > 1)


def _subjects(
    model: Model,
) -> tuple[dict[Id[Unit] | None, Id[Document]], dict[Id[AspectNode], Id[Document]]]:
    """The first document of each unit and of each location; the `None` unit key is the design root's."""
    by_unit: dict[Id[Unit] | None, Id[Document]] = {}
    by_location: dict[Id[AspectNode], Id[Document]] = {}
    for (is_location, subject), claimed in _claims(model).items():
        if is_location:
            by_location[cast("Id[AspectNode]", subject)] = claimed[0]
        else:
            by_unit[cast("Id[Unit] | None", subject)] = claimed[0]
    return by_unit, by_location


def _printer_of_unit(model: Model, unit: Id[Unit], by_unit: dict[Id[Unit] | None, Id[Document]]) -> Id[Document] | None:
    """The document of the nearest unit above `unit` (itself first) that has one."""
    return next((by_unit[u] for u in unit_chain(model, unit) if u in by_unit), None)


_subjects_of = Memo(_subjects)


def _unit_printer(model: Model, unit: Id[Unit]) -> Id[Document] | None:
    """The document of the nearest unit above `unit` (itself first) that has one; a unit set never takes the root's."""
    return _printer_of_unit(model, unit, _subjects_of(model)[0])


def unit_has_printer(model: Model, unit: Id[Unit]) -> bool:
    """Whether a document prints `unit`'s interior: its subject is the unit or a unit holding it."""
    return _unit_printer(model, unit) is not None


def own_document(model: Model, unit: Id[Unit]) -> Id[Document] | None:
    """The unit's own document when its pages hold a SCHEMATIC, which draws it in full (UNIT-OUTLINE); else `None`."""
    document = _subjects_of(model)[0].get(unit)
    return document if document is not None and PageKind.SCHEMATIC in document_page_kinds(model, document) else None


def printed_by_release(model: Model, unit: Id[Unit] | None) -> bool:
    """Whether `unit`, or a unit above it, is marked `from_release`: its own release prints its interior; false for none."""
    table = units(model)
    return unit is not None and any(table[one].from_release for one in unit_chain(model, unit))


def printing_document(model: Model, unit: Id[Unit] | None, location: Id[AspectNode] | None) -> Id[Document] | None:
    """The one document printing the set of `unit` at `location`; none if no document does.

    A set keyed by a unit and a place (a device its strips feed) takes the place's own document,
    else the unit's printer; a unit's own interior set (no place) takes the unit's.
    """
    by_unit, by_location = _subjects_of(model)
    if unit is not None:
        placed = by_location.get(location)
        found = placed or _unit_printer(model, unit)
        return by_unit.get(None) if found is None and location is not None else found
    return by_location.get(location) or by_unit.get(None)


def _printers(model: Model) -> dict[Id[DrawingSet], Id[Document]]:
    """Each drawing set that a document prints, to that document."""
    found: dict[Id[DrawingSet], Id[Document]] = {}
    for drawing_set in layout_of(model, DrawingSet).values():
        document = printing_document(model, set_unit(drawing_set), drawing_set.location)
        if document is not None:
            found[drawing_set.id] = document
    return found


set_printers = Memo(_printers)
