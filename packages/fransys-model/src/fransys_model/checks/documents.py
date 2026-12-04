"""Validators on a document: its `unit_name` resolves to one unit (spec unit-subject-by-name); its export names hold no folded sign."""

from typing import TYPE_CHECKING, Any, Final

from fransys_model.checks._finding import ordered
from fransys_model.derive.export_set import export_set
from fransys_model.derive.facts.export_signs import export_name_unfit, file_name_unfit
from fransys_model.derive.facts.system_document import is_system_document
from fransys_model.derive.facts.unit_names import unit_name_unresolved, units_named
from fransys_model.vocab.codes import finding
from fransys_model.vocab.tables import documents, projects, unit_releases
lazy from fransys_model.kernel import Finding

if TYPE_CHECKING:
    from fransys_model.kernel import Id, Model

DOCUMENT_UNIT_UNRESOLVED: Final[str] = "DOCUMENT_UNIT_UNRESOLVED"
SYSTEM_DOCUMENT_NO_PROJECT: Final[str] = "SYSTEM_DOCUMENT_NO_PROJECT"
EXPORT_NAME_CHARACTER: Final[str] = "EXPORT_NAME_CHARACTER"


def check_documents(model: Model) -> tuple[Finding, ...]:
    """Check every `Document.unit_name` resolves to one unit.

    Zero or several `units_named` ids: `DOCUMENT_UNIT_UNRESOLVED` (`ERROR`), subject the document; a `SYSTEM` document
    with no `Project` is `SYSTEM_DOCUMENT_NO_PROJECT`. Findings sorted by `(code, subjects, message)`.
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
    return ordered([*found, *_system_without_project(model)])


def _system_without_project(model: Model) -> list[Finding]:
    """One `SYSTEM_DOCUMENT_NO_PROJECT` per `SYSTEM` document while the model holds no `Project`."""
    if projects(model):
        return []
    message = "A SYSTEM document names the project title, and this design declares no Project."
    return [finding(SYSTEM_DOCUMENT_NO_PROJECT, (doc.id,), message) for doc in documents(model).values() if is_system_document(model, doc.id)]


def check_export_names(model: Model) -> tuple[Finding, ...]:
    """Refuse a project number, release name or document stem that the export file name would rewrite.

    A sign character other than the export `ref_sign` (`=`, `+` by default) would become the `ref_sign`, so two names could collide
    unseen: `EXPORT_NAME_CHARACTER` (`ERROR`), subject the record.
    """
    named = [
        *((r.id, "project number", r.number, 'd.project(title=..., number="P-1001", ...)') for r in projects(model).values()),
        *((r.id, "release name", r.name, '@fr.unit("pump-skid", revision=1, ...)') for r in unit_releases(model).values()),
        *((r.id, "document cover stem", r.key[1], 'fr.document(preset, subject, cover=Path("cover.md"))') for r in documents(model).values()),
    ]
    found = [_unfit(model, *entry) for entry in named]
    return ordered([*(item for item in found if item is not None), *_composed_unfit(model)])


def _composed_unfit(model: Model) -> list[Finding]:
    """One finding per reason Windows refuses a composed file name of `export_set`, naming the first such file."""
    seen: dict[str, Finding] = {}
    for row in export_set(model, None):
        why = file_name_unfit(row.name)
        if why is not None and why not in seen:
            message = f"export file name {row.name!r} holds {why}, which Windows refuses. Rename the name it comes from."
            seen[why] = finding(EXPORT_NAME_CHARACTER, () if row.subject is None else (row.subject,), message)
    return list(seen.values())


def _unfit(model: Model, record: Id[Any], what: str, text: str, write: str) -> Finding | None:
    char = export_name_unfit(model, text)
    if char is None:
        return None
    message = (
        f"{what} {text!r} holds {char!r}, which the export file name would turn into the reference sign. Rename it without {char!r}. Write: {write}"
    )
    return finding(EXPORT_NAME_CHARACTER, (record,), message)
