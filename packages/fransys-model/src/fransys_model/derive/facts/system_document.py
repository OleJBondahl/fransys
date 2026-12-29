"""The one reader of whether a document covers the whole system."""

from fransys_model.vocab.tables import documents
lazy from fransys_model.derive.document_unit import record_unit
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab import Document


def is_system_document(model: Model, document: Id[Document]) -> bool:
    """Whether the document, by id, covers the whole system (the one home of that question)."""
    record = documents(model)[document]
    return record.location is None and record.unit_name is None and record_unit(model, record) is None


def is_keep_document(model: Model, document: Id[Document]) -> bool:
    """Whether the document, by id, keeps named units or items, and so drops the rest."""
    record = documents(model)[document]
    return bool(record.keep_units or record.keep_items)
