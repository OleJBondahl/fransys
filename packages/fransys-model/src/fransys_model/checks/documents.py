"""Validators on a document: its `unit_name` resolves to one unit (spec unit-subject-by-name); its export names hold no folded sign."""

from typing import TYPE_CHECKING, Any, Final

from fransys_model.derive.export_set import export_set
from fransys_model.derive.facts.children import parent_item, unit_parent
from fransys_model.derive.facts.export_signs import export_name_unfit, file_name_unfit
from fransys_model.derive.facts.item_predicates import is_cable
from fransys_model.derive.facts.system_document import is_system_document
from fransys_model.derive.facts.unit_names import unit_name_unresolved, units_named
from fransys_model.derive.facts.units import is_harness, item_unit
from fransys_model.vocab.codes import finding
from fransys_model.vocab.finding_ref import ref
from fransys_model.vocab.tables import documents, projects, unit_releases, units
lazy from fransys_model.kernel import Finding, findings_sorted

if TYPE_CHECKING:
    from fransys_model.kernel import Id, Model

DOCUMENT_UNIT_UNRESOLVED: Final[str] = "DOCUMENT_UNIT_UNRESOLVED"
SYSTEM_DOCUMENT_NO_PROJECT: Final[str] = "SYSTEM_DOCUMENT_NO_PROJECT"
EXPORT_NAME_CHARACTER: Final[str] = "EXPORT_NAME_CHARACTER"
DOCUMENT_KEEP_NOT_TOP_LEVEL: Final[str] = "DOCUMENT_KEEP_NOT_TOP_LEVEL"


def check_documents(model: Model) -> tuple[Finding, ...]:
    """Check every `Document.unit_name` resolves to one unit.

    Zero or several `units_named` ids: `DOCUMENT_UNIT_UNRESOLVED`; no `Project`: `SYSTEM_DOCUMENT_NO_PROJECT`;
    a kept member below the top level, or a cable or harness: `DOCUMENT_KEEP_NOT_TOP_LEVEL`. Sorted findings.
    """
    found = []
    for document in documents(model).values():
        if document.unit_name is None:
            continue
        matches = units_named(model, document.unit_name)
        if len(matches) == 1:
            continue
        message = unit_name_unresolved(model, document.unit_name)
        found.append(finding(DOCUMENT_UNIT_UNRESOLVED, (document.id,), message))
    return findings_sorted([*found, *_system_without_project(model), *_kept_below_top_level(model)])


def _system_without_project(model: Model) -> list[Finding]:
    """One `SYSTEM_DOCUMENT_NO_PROJECT` per whole-system document while the model holds no `Project`."""
    if projects(model):
        return []
    message = "A document of the whole system names the project title, and this design declares no Project."
    return [finding(SYSTEM_DOCUMENT_NO_PROJECT, (doc.id,), message) for doc in documents(model).values() if is_system_document(model, doc.id)]


def _kept_below_top_level(model: Model) -> list[Finding]:
    found = []
    for document in documents(model).values():
        kept: list[tuple[Id[Any], str | None]] = [(unit, _inside(unit_parent(model, unit))) for unit in document.keep_units]
        kept += [(item, _item_not_top_level(model, item)) for item in document.keep_items]
        for member, why in kept:
            if why is not None:
                message = f"A document keeps {ref(member)}, which {why}; keep names top-level units and items only."
                found.append(finding(DOCUMENT_KEEP_NOT_TOP_LEVEL, (document.id, member), message))
    return found


def _item_not_top_level(model: Model, item: Id[Any]) -> str | None:
    if is_cable(model, item) or is_harness(model, item):
        return "is a cable or harness"
    return _inside(item_unit(model, item) or parent_item(model, item))


def _inside(holder: Id[Any] | None) -> str | None:
    return None if holder is None else f"sits inside {ref(holder)}"


def check_export_names(model: Model) -> tuple[Finding, ...]:
    """Refuse a project number, release name or document name that the export file name would rewrite.

    A sign character other than the export `ref_sign` (`=`, `+` by default) would become the `ref_sign`, so two names could collide
    unseen: `EXPORT_NAME_CHARACTER` (`ERROR`), subject the record.
    """
    named = [
        *((r.id, "project number", r.number) for r in projects(model).values()),
        *((r.id, "release name", r.name) for r in unit_releases(model).values()),
        *((r.id, "document name", r.name) for r in documents(model).values()),
    ]
    found = [_unfit(model, *entry) for entry in named]
    return findings_sorted([*(item for item in found if item is not None), *_composed_unfit(model)])


def _composed_unfit(model: Model) -> list[Finding]:
    """One finding per reason Windows refuses a composed file name of the system set or a unit's, naming the first such file."""
    seen: dict[str, Finding] = {}
    owners = (None, *units(model))
    for owner, row in ((unit, row) for unit in owners for row in export_set(model, unit)):
        why = file_name_unfit(row.name)
        if why is not None and why not in seen:
            message = f"export file name {row.name!r} holds {why}, which Windows refuses. Rename the name it comes from."
            subject = row.subject or owner
            seen[why] = finding(EXPORT_NAME_CHARACTER, () if subject is None else (subject,), message)
    return list(seen.values())


def _unfit(model: Model, record: Id[Any], what: str, text: str) -> Finding | None:
    char = export_name_unfit(model, text)
    if char is None:
        return None
    message = (
        f"{what} {text!r} holds {char!r}, which the export file name would turn into the reference sign. "
        f'Rename it without {char!r}, or set a ref_sign the name does not hold. Write: [export] ref_sign = "-"'
    )
    return finding(EXPORT_NAME_CHARACTER, (record,), message)
