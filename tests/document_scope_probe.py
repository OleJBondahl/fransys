"""The `document_scope` probe shared by the two RO-1 selection tests: a `Document` per label, fields as names."""

from typing import Any
lazy from collections.abc import Iterable

from _model_build_cover import CABINET_PAGES, SYSTEM_PAGES

from fransys_model.derive.bom import TOP_LEVEL
from fransys_model.derive.document_scope import DocumentScope, _document_scope
from fransys_model.kernel import Id, Model, Origin, freeze, make_id, merge, natural_key
from fransys_model.vocab import Document, PageKind
from fransys_model.vocab.tables import aspect_nodes, items, units


def name(model: Model, id_: Id[Any] | None) -> str | None:
    """The authoring key of an item, unit or aspect node id, joined by `/`."""
    if id_ is None:
        return None
    table = {"item": items, "unit": units, "aspect_node": aspect_nodes}[id_.kind]
    return "/".join(str(k) for k in table(model)[id_].key)


def names(model: Model, ids: Iterable[Id[Any]]) -> tuple[str | None, ...]:
    return tuple(name(model, i) for i in ids)


def document(label: str, pages: tuple[PageKind, ...], *, location: Id[Any] | None = None, unit: Id[Any] | None = None) -> Document:
    key = ("probe", label)
    return Document(
        id=make_id(Document, key),
        key=key,
        name=key[-1],
        pages=pages,
        location=location,
        cover="",
        notes=None,
        unit=unit,
    )


def subject(model: Model, label: str) -> Document:
    """The probe's `Document` for `label`: `system`, or `unit:`, `location:` + key."""
    kind, _, key = label.partition(":")
    if kind == "system":
        return document(label, SYSTEM_PAGES)
    table = {"unit": units, "location": aspect_nodes}[kind]
    found = next(i for i, r in table(model).items() if "/".join(str(k) for k in r.key) == key)
    return document(
        label,
        CABINET_PAGES,
        location=found if kind == "location" else None,
        unit=found if kind == "unit" else None,
    )


def document_scope(model: Model, record: Document) -> DocumentScope:
    """`_document_scope` of a probe record, which a model holds so that `document_reading` reads it by id."""
    draft = merge(model)
    draft.add(record, origin=Origin(file="probe", line=1, note="probe"))
    return _document_scope(freeze(draft), record)


def field(model: Model, scope: DocumentScope, field_name: str) -> object:
    value = getattr(scope, field_name)
    if field_name == "unit":
        return name(model, value)
    if field_name == "bom_scope":
        return "TOP_LEVEL" if value is TOP_LEVEL else name(model, value)
    if field_name == "cables":
        return names(model, [c.cable for c in value])
    if field_name == "strips":
        return tuple(sorted(names(model, value), key=lambda n: (natural_key((n or "").rsplit("/", 1)[-1]), n or "")))  # equal designations tie by id
    return tuple(sorted(names(model, value), key=str)) if field_name == "connector_items" else names(model, value)


def cases(expected: dict[str, Any], field_name: str, built: set[str]) -> list[tuple[str, str, Any]]:
    return [(m, d, sel[field_name]) for m, docs in expected.items() for d, sel in docs.items() if m in built]


def check(models: dict[str, Model], model_name: str, label: str, field_name: str, want: object) -> None:
    model = models[model_name]
    got = field(model, document_scope(model, subject(model, label)), field_name)
    want = tuple(want) if isinstance(want, list) else want
    if got != want:
        raise AssertionError((model_name, label, field_name, got, want))
