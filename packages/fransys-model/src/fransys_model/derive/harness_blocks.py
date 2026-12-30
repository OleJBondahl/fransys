"""The cable blocks a harness document draws: its cables, and the block each draws at (pdf-0015)."""

from fransys_model.derive.facts.unit_index import item_unit
from fransys_model.vocab import PageKind
from fransys_model.vocab.tables import documents, items, parts
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab import Document, Item

from .cable_drawing import cable_block_key, cable_subject, drawn_blocks
from .document_scope import document_scope
from .document_sets import printed_by_release
from .drawn_wires import wire_harness_subjects
from .harness import all_cables
from .order import in_designation_order
from .page_presets import document_page_kinds
from .rows_cable_run import CableBlockRef
lazy from .rows import HarnessCable

__all__ = [
    "cable_blocks",
    "harness_cables_for",
    "harness_runs",
    "requests_harness_pages",
    "run_label",
    "system_has_no_cable_or_harness",
    "unshown_cables",
]


def requests_harness_pages(pages: tuple[PageKind, ...]) -> bool:
    """Whether `pages` holds `CONTENTS` or `HARNESS_DRAWING`, the page kinds that show cables.

    The one home of this test: `harness_cables_for` reads it, since the
    `CONTENTS` table prints the cables' rows and `HARNESS_DRAWING` draws them.
    """
    return PageKind.CONTENTS in pages or PageKind.HARNESS_DRAWING in pages


def harness_cables_for(model: Model, document: Id[Document], pages: tuple[PageKind, ...]) -> tuple[HarnessCable, ...]:
    """The subject's cables: SYSTEM all top-level, a unit its own only.

    `document` is the document's id.
    """
    if not requests_harness_pages(pages):
        return ()
    return document_scope(model, document).cables


def system_has_no_cable_or_harness(model: Model, document: Id[Document], blocks: tuple[CableBlockRef, ...]) -> bool:
    """A document of no location (the system's or a unit's) with no cable or harness block.

    `document` is the document's id; `blocks` are its `cable_blocks`.
    """
    return documents(model)[document].location is None and not blocks


_NO_PART = "No part number"


def _part_line(cable: HarnessCable) -> str:
    """The block's part line (pdf-0021): mpn, description, cores x cross_section; unset ones omitted."""
    if not cable.mpn:
        return _NO_PART
    composite = None
    if cable.core_count is not None and cable.part_cross_section:
        composite = f"{cable.core_count} x {cable.part_cross_section}"
    return _join_part_line(cable.mpn, cable.description, composite)


def _join_part_line(*texts: str | None) -> str:
    """The one part-line format, the lone cable's and the harness's: set texts, comma-joined."""
    return ", ".join(text for text in texts if text)


def _harness_line(model: Model, subject: Id[Item]) -> str:
    """A harness block's part line: its own part's, or none."""
    part_id = items(model)[subject].part
    if part_id is None:
        return _NO_PART
    part = parts(model)[part_id]
    return _join_part_line(part.mpn, part.description)


def cable_blocks(model: Model, document: Id[Document], cables: tuple[HarnessCable, ...]) -> tuple[CableBlockRef, ...]:
    """The document's blocks, one per `cable_subject` and wired harness, in designation order.

    A document reads absolutely unless it is a unit document, whose reading is its unit.

    `document` is the document's id.
    """
    scope = document_scope(model, document)
    lines: dict[Id[Item], str] = {}
    for cable in cables:
        subject = cable_subject(model, cable.cable)
        if subject not in lines:
            lines[subject] = _part_line(cable) if subject == cable.cable else _harness_line(model, subject)
    for wired in scope.harnesses:
        lines.setdefault(wired, _harness_line(model, wired))
    ordered = in_designation_order(model, lines)
    return tuple(CableBlockRef(key=cable_block_key(scope.unit, subject), line=lines[subject]) for subject in ordered)


def harness_runs(model: Model, document: Id[Document], pages: tuple[PageKind, ...]) -> tuple[CableBlockRef, ...] | None:
    """The blocks of the document's cable pages, the one home of "which cables does it draw".

    `None`: a SYSTEM document with no top-level cable or harness prints no cable page. `()`: no
    block otherwise, so one no-drawings page. `document` is the document's id.
    """
    blocks = cable_blocks(model, document, harness_cables_for(model, document, pages))
    return None if system_has_no_cable_or_harness(model, document, blocks) else blocks


def unshown_cables(model: Model) -> tuple[Id[Item], ...]:
    """The cables and harnesses with a block that no document draws or lists by core; none without a document.

    One inside a unit taken from a release is not this model's to show. Absolute order of the blocks.
    """
    if not documents(model):
        return ()
    shown: set[Id[Item]] = set()  # cables and wired harnesses: two kinds of item, so one set
    for document in documents(model):
        kinds, scope = document_page_kinds(model, document), document_scope(model, document)
        shown |= {cable.cable for cable in scope.cables} if PageKind.HARNESS_DRAWING in kinds else set()
        shown |= set(scope.listed_cables) if PageKind.CORE_LIST in kinds else set()
        if not {PageKind.HARNESS_DRAWING, PageKind.CORE_LIST}.isdisjoint(kinds):
            shown |= set(scope.harnesses)
    missing = {cable_subject(model, cable.cable) for cable in all_cables(model) if cable.cable not in shown}
    missing |= set(wire_harness_subjects(model)) - shown
    return tuple(
        subject
        for subject in dict.fromkeys(subject for _, subject in drawn_blocks(model))
        if subject in missing and not ((unit := item_unit(model, subject)) is not None and printed_by_release(model, unit))
    )


def run_label() -> str:
    """The Typst label of the cable pages: the first one's anchor and the page index row's link."""
    return "cable-pages"
