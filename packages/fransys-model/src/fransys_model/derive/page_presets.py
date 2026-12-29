"""A document's page kinds, and what each page kind is (root DESIGN 9).

The one home of the page list: pdf assembles exactly these pages and render draws their sheets.
"""

from fransys_model.kernel import ModelError
from fransys_model.vocab import PageKind
from fransys_model.vocab.page_forms import PAGE_FORMS
from fransys_model.vocab.tables import documents
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab import Document
lazy from fransys_model.vocab.page_forms import PageForm

from .facts.system_document import is_keep_document
from .rows_page import PagePreset

__all__ = ["document_page_kinds", "has_form", "page_preset"]


def document_page_kinds(model: Model, document: Id[Document]) -> tuple[PageKind, ...]:
    """The pages one document will contain, in order.

    The record's `pages` in canonical order, with NOTES dropped when the record has no notes
    text. `fransys_pdf.source` assembles exactly these pages.
    """
    record = documents(model)[document]
    resolved = tuple(kind for kind in PageKind if kind in record.pages)
    if record.notes is None:
        resolved = tuple(kind for kind in resolved if kind is not PageKind.NOTES)
    if is_keep_document(model, document):
        resolved = tuple(kind for kind in resolved if kind is not PageKind.SCHEMATIC)
    return resolved


def page_preset(kind: PageKind) -> PagePreset:
    """What `kind` is: its `PageForm`, its `ListKey` (lists only) and whether it frames itself.

    Pure data from `vocab.page_forms`; `fransys_pdf` builds each page from it. A kind with no
    entry raises a `ModelError` naming the kind, never a default.

    Example: `page_preset(PageKind.PARTS_LIST)` has form `LIST` and list key `BOM`.
    """
    if kind not in PAGE_FORMS:
        msg = f"no page preset for {kind!r}"
        raise ModelError(msg)
    form, list_key, self_framed = PAGE_FORMS[kind]
    return PagePreset(kind=kind, form=form, list_key=list_key, self_framed=self_framed)


def has_form(pages: tuple[PageKind, ...], form: PageForm) -> bool:
    """True when a page of `form` stands in `pages`."""
    return any(page_preset(kind).form is form for kind in pages)
