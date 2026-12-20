"""The one reader of each house text record: derive reads a table here, never anywhere else (SO3).

A model the facade did not build holds no record: each accessor then raises, naming the table.
"""

lazy from decimal import Decimal

from fransys_model.kernel import Id, Model, SchemaError
from fransys_model.layout import (
    DesignationForm,
    ExportForm,
    FrameForm,
    Lists,
    ReferenceText,
    RevisionForm,
    RevisionTableForm,
    StubText,
    TitleBlockForm,
    WireLabelText,
    WiringForm,
    Words,
    layout_of,
)
from fransys_model.layout.tables import _one
from fransys_model.vocab.tables import kind_of
lazy from fransys_model.layout.house_text import FrontPages
lazy from fransys_model.vocab.document import Document

__all__ = [
    "designation_form_of",
    "diagram_count_of",
    "export_form_of",
    "frame_form_of",
    "front_count_of",
    "lists_of",
    "reference_text_of",
    "revision_form_of",
    "revision_table_form_of",
    "stub_text_of",
    "title_block_form_of",
    "wire_label_text_of",
    "wire_size",
    "word",
]


def reference_text_of(model: Model) -> ReferenceText:
    """The `[reference]` record of `model`."""
    return _one(model, ReferenceText, "no text for that settings table")


def frame_form_of(model: Model) -> FrameForm:
    """The `[frame]` record of `model`."""
    return _one(model, FrameForm, "no text for that settings table")


def stub_text_of(model: Model) -> StubText:
    """The `[stub]` record of `model`."""
    return _one(model, StubText, "no text for that settings table")


def wire_label_text_of(model: Model) -> WireLabelText:
    """The `[wire_label]` record of `model`."""
    return _one(model, WireLabelText, "no text for that settings table")


def lists_of(model: Model) -> Lists:
    """The `[lists]` record of `model`."""
    return _one(model, Lists, "no text for that settings table")


def designation_form_of(model: Model) -> DesignationForm:
    """The `[designation]` record of `model`."""
    return _one(model, DesignationForm, "no text for that settings table")


def wiring_form_of(model: Model) -> WiringForm:
    """The `[wiring]` record of `model`: the size of a control wire the call gave none."""
    return _one(model, WiringForm, "no text for that settings table")


def wire_size(model: Model, mm2: Decimal | None) -> Decimal:
    """A wire's size: `mm2`, else the `[wiring]` control size when neither its call nor its row gave one (WM1)."""
    return wiring_form_of(model).control_size_mm2 if mm2 is None else mm2


def export_form_of(model: Model) -> ExportForm:
    """The `[export]` record of `model`: the form of every export name, file and CSV."""
    return _one(model, ExportForm, "no text for that settings table")


def title_block_form_of(model: Model) -> TitleBlockForm:
    """The `[title_block]` record of `model`."""
    return _one(model, TitleBlockForm, "no text for that settings table")


def revision_table_form_of(model: Model) -> RevisionTableForm:
    """The `[revision_table]` record of `model`."""
    return _one(model, RevisionTableForm, "no text for that settings table")


def revision_form_of(model: Model) -> RevisionForm:
    """The `[revision]` record of `model`."""
    return _one(model, RevisionForm, "no text for that settings table")


def word(model: Model, key: str) -> str:
    """The printed word `key` of the `[words]` table; raises naming the key when it is absent."""
    table = _one(model, Words, "no text for that settings table").words
    if key not in table:
        msg = f'[words] has no key "{key}"; known: {", ".join(table)}'
        raise SchemaError(msg, kind=kind_of(Words))
    return table[key]


def _front_record(model: Model, document: Id[Document]) -> FrontPages:
    """The `layout.front_pages` record of `document`; raises naming the document when the facade wrote none."""
    found = (one for one in layout_of(model, FrontPages).values() if one.document == document)
    record = next(found, None)
    if record is None:
        msg = f"this model carries no layout.front_pages record for document {document}: build it through `fransys.build`"
        raise SchemaError(msg, kind="layout.front_pages")
    return record


def diagram_count_of(model: Model, document: Id[Document]) -> int:
    """The block diagram sheets `document` prints before its drawn pages."""
    found = _front_record(model, document).diagrams
    if found is None:
        msg = f"the diagram sheet count of document {document} is not written yet: it follows the diagram layout"
        raise SchemaError(msg, kind="layout.front_pages")
    return found


def front_count_of(model: Model, document: Id[Document]) -> int:
    """The `layout.front_pages` count of `document`, its Typst front pages."""
    return _front_record(model, document).count
