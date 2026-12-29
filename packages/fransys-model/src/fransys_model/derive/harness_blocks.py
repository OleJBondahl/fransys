"""The cable blocks a harness document draws: its cables, and the block each draws at (pdf-0015)."""

from fransys_model.derive.facade_reads import mpn_text
from fransys_model.derive.facts.unit_index import item_unit
from fransys_model.derive.facts.units import is_harness
from fransys_model.vocab import PageKind
from fransys_model.vocab.tables import documents, items, parts
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab import Document, Item

from .cable_drawing import cable_block_key, cable_subject, drawn_blocks
from .cable_runs import cable_runs
from .designation import printed_designation
from .document_scope import document_scope
from .page_presets import document_page_kinds
from .rows_cable_run import CableBlockRef, CableRun
lazy from .rows import HarnessCable

__all__ = [
    "cable_blocks",
    "harness_cables_for",
    "harness_runs",
    "requests_harness_pages",
    "run_label",
    "system_has_no_cable_or_harness",
    "undrawn_harnesses",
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


def _part_line(cable: HarnessCable) -> str:
    """The page's part line (pdf-0021): mpn, description, cores x cross_section; unset ones omitted."""
    composite = None
    if cable.core_count is not None and cable.part_cross_section:
        composite = f"{cable.core_count} x {cable.part_cross_section}"
    return _join_part_line(cable.mpn, cable.description, composite)


def _join_part_line(*texts: str | None) -> str:
    """The one part-line format, the lone cable's and the harness's: set texts, comma-joined."""
    return ", ".join(text for text in texts if text)


def _harness_block(model: Model, subject: Id[Item], key: str) -> CableBlockRef:
    """A harness block: in the run of the harness's own part, or of none."""
    part_id = items(model)[subject].part
    if part_id is None:
        return CableBlockRef(key=key, mpn="", line="", name=printed_designation(model, subject))
    part = parts(model)[part_id]
    return CableBlockRef(key=key, mpn=mpn_text(part.mpn), line=_join_part_line(part.mpn, part.description))


def cable_blocks(model: Model, document: Id[Document], cables: tuple[HarnessCable, ...]) -> tuple[CableBlockRef, ...]:
    """The document's blocks, one per `cable_subject`, each at its first cable's place.

    A document reads absolutely unless it is a unit document, whose reading is its unit. A
    harness with wires gets its one block too (`DocumentScope.harnesses`), after the cable blocks.

    `document` is the document's id.
    """
    scope = document_scope(model, document)
    unit = scope.unit
    blocks: dict[str, CableBlockRef] = {}
    for cable in cables:
        subject = cable_subject(model, cable.cable)
        key = cable_block_key(unit, subject)
        if key in blocks:
            continue
        blocks[key] = (
            CableBlockRef(key=key, mpn=mpn_text(cable.mpn), line=_part_line(cable)) if subject == cable.cable else _harness_block(model, subject, key)
        )
    for wired in scope.harnesses:
        key = cable_block_key(unit, wired)
        blocks.setdefault(key, _harness_block(model, wired, key))
    return tuple(blocks.values())


def harness_runs(model: Model, document: Id[Document], pages: tuple[PageKind, ...]) -> tuple[CableRun, ...] | None:
    """The document's cable runs, the one home of "which cable pages does it print".

    `None`: a SYSTEM document with no top-level cable or harness prints no cable page. `()`: no
    block otherwise, so one no-drawings page. `document` is the document's id.
    """
    blocks = cable_blocks(model, document, harness_cables_for(model, document, pages))
    if system_has_no_cable_or_harness(model, document, blocks):
        return None
    return cable_runs(blocks)


def undrawn_harnesses(model: Model) -> tuple[Id[Item], ...]:
    """The top-level harnesses with a block that no document's harness page draws."""
    drawn: set[str] = set()
    for document in documents(model):
        kinds = document_page_kinds(model, document)
        if PageKind.HARNESS_DRAWING in kinds:
            drawn.update(block.key for block in cable_blocks(model, document, harness_cables_for(model, document, kinds)))
    return tuple(
        subject
        for unit, subject in drawn_blocks(model)
        if unit is None and item_unit(model, subject) is None and is_harness(model, subject) and cable_block_key(unit, subject) not in drawn
    )


def run_label(index: int) -> str:
    """The Typst label of cable run `index`: its page's anchor and its page index row's link."""
    return f"run-{index}"
