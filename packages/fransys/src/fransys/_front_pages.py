"""The front matter's page count, compiled alone by Typst once per covered document and stored as a model value (model-0462)."""

from typing import TYPE_CHECKING, cast

import fransys_pdf
import fransys_render

from fransys_model.derive import (
    DiagramSheet,
    PageForm,
    covered_documents,
    diagram_sheets,
    document_ids,
    document_page_kinds,
    document_sheets_of,
    has_form,
    pdf_texts,
)
from fransys_model.kernel import Origin, evolve
from fransys_model.layout import front_pages_records

from ._typst_compile import typst_compiler

if TYPE_CHECKING:
    from collections.abc import Mapping

    from electrical_symbols import Library
    from fransys_model.kernel import Id, Model
    from fransys_model.vocab import Document

    from .settings import Settings

__all__ = ["with_diagram_count", "with_front_count"]

_ORIGIN = Origin(file="fransys/_front_pages.py", line=0, note="the front matter's Typst page count")


def with_front_count(model: Model, library: Library, settings: Settings) -> tuple[Model, Mapping[Id[Document], int]]:
    """`model` with one `FrontPages` record per document: its Typst front count (0 without a cover), written before layout (R4512).

    The counts come back too: `with_diagram_count` rewrites the records with them.
    """
    sheets = fransys_render.sheets(document_sheets_of(model, ()), library)
    compiler = typst_compiler(settings)
    pdf = cast("Mapping[str, float]", settings.pdf)
    counts = dict.fromkeys(document_ids(model), 0)
    for document in covered_documents(model):
        text = fransys_pdf.source(model, document, {}, sheets, None, links={}, diagrams=(), pdf=pdf, front_only=True, **pdf_texts(model))
        compiled = compiler.compile(input=text.encode("utf-8"), format="svg")
        # typst-py returns one `bytes` for a one-page document and a list of `bytes` for more (confirmed by compiling both)
        counts[document] = len(compiled) if isinstance(compiled, list) else 1
    return evolve(model, put=front_pages_records(counts), origin=_ORIGIN), counts


def with_diagram_count(model: Model, counts: Mapping[Id[Document], int], diagrams: tuple[DiagramSheet, ...]) -> Model:
    """`model` with each `FrontPages` record's diagram sheet count written, after the diagram layout placed the sheets."""
    old = tuple(record.id for record in front_pages_records(counts))
    shown = (one for one in counts if has_form(document_page_kinds(model, one), PageForm.BLOCK_DIAGRAM))
    found = dict.fromkeys(counts, 0) | {one: len(diagram_sheets(model, one, diagrams)) for one in shown}
    return evolve(model, remove=old, put=front_pages_records(counts, found), origin=_ORIGIN)
