"""The one reader of which diagram reading a document takes (R6190)."""

from typing import cast

from fransys_model.vocab.tables import documents
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab.core import Unit
lazy from fransys_model.vocab.document import Document

from .document_unit import document_unit
from .facts.system_document import is_keep_document, is_system_document

__all__ = ["document_reading", "is_system_reading", "reading_unit"]


def is_system_reading(model: Model, reading: Id[Unit] | Id[Document] | None) -> bool:
    """Whether `reading` is the whole system's: `None`, or a keep document's."""
    return reading is None or reading in documents(model)


def reading_unit(model: Model, reading: Id[Unit] | Id[Document] | None) -> Id[Unit] | None:
    """The unit of `reading`; `None` for the system's, a keep document's included."""
    return None if is_system_reading(model, reading) else cast("Id[Unit]", reading)


def document_reading(model: Model, document: Id[Document]) -> tuple[Id[Unit] | Id[Document] | None, ...]:
    """The readings `document` draws: `(unit,)`, `(None,)` the system's, `(document,)` a keep document's, `()` none."""
    if is_keep_document(model, document):
        return (document,)
    unit = document_unit(model, document)
    return (unit,) if unit is not None else (None,) if is_system_document(model, document) else ()
