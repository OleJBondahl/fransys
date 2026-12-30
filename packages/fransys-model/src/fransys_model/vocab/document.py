"""Vocabulary: the authored document, a deliverable's definition (vocabulary.md, decision 0023)."""

from typing import Any

from fransys_model.kernel import AuthoringKey, Id, SchemaError, Value, record

from .aspects import AspectNode
from .core import Item, Unit
from .enums import PageKind


@record(kind="document")
class Document:
    """The authored definition of one deliverable: a name, its pages, a subject and its texts.

    Example: `Document(name="cab", pages=(PageKind.SCHEMATIC,), location=<the +C1 node>, cover=None,
    notes=None)`. The subject is at most one of `location`, `unit` (a unit's own id) and `unit_name` (a `UnitRelease` name, plain
    text resolved by `derive.document_unit`) and `items` (the cables and harnesses it names); none is the whole system. No page number,
    coordinate or layout reference is held; `layout.drawing_set` is found by location.
    `name` is the file's name; `cover` and `notes` are `None` when dropped. The facade stores the Markdown text,
    so the PDF is a function of the model. `logo` is `None` or SVG text for the title block's logo cell, read like `cover` by `fr.document`.
    `notice` is the title block's IP notice cell text; `""` fills an empty cell (decision
    model-0225).
    """

    id: Id[Document]
    key: AuthoringKey
    name: str
    pages: tuple[PageKind, ...]
    location: Id[AspectNode] | None
    cover: str | None
    notes: str | None
    unit: Id[Unit] | None = None
    unit_name: str | None = None
    items: tuple[Id[Item], ...] = ()
    logo: str | None = None
    notice: str = ""
    ext: frozendict[str, Value] = frozendict()

    def __post_init__(self) -> None:
        """Refuse two subjects."""
        holder: Id[Any] | None = self.id if type(self.id) is Id else None
        chosen = sum(subject is not None for subject in (self.location, self.unit, self.unit_name)) + bool(self.items)
        if chosen > 1:
            msg = f"a document covers at most one of a location, a unit, a unit release name and named items, not {chosen}"
            raise SchemaError(msg, kind="document", record_id=holder)
