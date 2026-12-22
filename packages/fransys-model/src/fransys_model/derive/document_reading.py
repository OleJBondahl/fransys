"""The one reader of which diagram reading a document takes (R6190)."""

lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab.core import Unit
lazy from fransys_model.vocab.document import Document

from .document_unit import document_unit
from .facts.system_document import is_system_document

__all__ = ["document_reading"]


def document_reading(model: Model, document: Id[Document]) -> tuple[Id[Unit] | None, ...]:
    """The readings `document` draws: `(unit,)` its unit's, `(None,)` the system's, `()` none."""
    unit = document_unit(model, document)
    return (unit,) if unit is not None else (None,) if is_system_document(model, document) else ()
