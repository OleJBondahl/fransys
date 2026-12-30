"""Drawing pages, shared by `document.py` and `checks.py` so they agree on "no drawings"."""

from typing import TYPE_CHECKING

from fransys_model.derive import (
    CableBlockRef,
    drawn_pages,
    harness_runs,
    schematic_page_ids,
    svg_keys,
)
from fransys_model.derive import replica_only_sets as matched_replica_only_sets
from fransys_model.derive.page_nav import outline_sheets, page_anchors
from fransys_model.vocab import PageKind

from ._cable_runs import cable_page
from ._doc import background
from ._geometry import text_margin
from ._links import page_links
from ._marks import sheet_mark
from ._typst import literal

if TYPE_CHECKING:
    from collections.abc import Mapping

    from fransys_model.derive import (
        DocumentRow,
        PageId,
        ReplicaOnlySet,
    )
    from fransys_model.derive.page_nav import ReferenceLink
    from fransys_model.kernel import Model

    from ._doc import Doc

NO_DRAWINGS = '#par(text("No drawings."))'


def schematic_pages(model: Model, record: DocumentRow, pages: tuple[PageKind, ...]) -> tuple[PageId, ...]:
    """The subject's drawing-set pages; empty for an item subject (no `pcb_review` yet)."""
    return schematic_page_ids(model, record.id, pages)


def replica_only_sets(model: Model, record: DocumentRow, pages: tuple[PageKind, ...]) -> tuple[ReplicaOnlySet, ...]:
    """The matched sets skipped as replica-only; empty without a location or unit subject."""
    return matched_replica_only_sets(model, record.id, pages)


def page_keys(model: Model, record: DocumentRow, pages_found: tuple[PageId, ...]) -> tuple[str, ...]:
    """The `svg_keys` key of each of `pages_found` as `record` draws it."""
    pages = {page.id: page for page in drawn_pages(model, record.id)}
    return tuple(svg_keys(model, pages[page])[record.id] for page in pages_found)


def _no_drawings_page(doc: Doc, kind: PageKind) -> str:
    """The one `No drawings.` page of `kind`."""
    margin, back = text_margin(doc[3], doc[6]["page_margin_mm"]), background(doc, kind, None)
    return f"#page(margin: {margin}, background: {back})[{NO_DRAWINGS}]"


def schematic_source(doc: Doc, svgs: Mapping[str, str], links: Mapping[PageId, tuple[ReferenceLink, ...]]) -> str:
    """The SCHEMATIC section: full-bleed pages, `n / N` counted per drawing set."""
    model, record, pages, sheet, _, _, _ = doc
    kind = PageKind.SCHEMATIC
    pages_found = schematic_pages(model, record, pages)
    keys = page_keys(model, record, pages_found)
    if not pages_found or any(key not in svgs for key in keys):
        return _no_drawings_page(doc, kind)
    blocks = []
    outline = outline_sheets(model, record.id, pages_found)
    targets = frozenset(link.target for found in links.values() for link in found)
    for index, (page, entry, key) in enumerate(zip(pages_found, outline, keys, strict=True)):
        image = f'#image(bytes({literal(svgs[key])}), format: "svg")'
        before, boxes = sheet_mark(entry), page_links(model, sheet, links[page], page_anchors(model, record.id, page, targets))
        back = background(doc, kind, index)
        blocks.append(f"#page(margin: 0mm, background: {back})[{before}{image}{boxes}]")
    return "\n#pagebreak()\n".join(blocks)


def block_missing_keys(blocks: tuple[CableBlockRef, ...], svgs: Mapping[str, str]) -> tuple[str, ...]:
    """The keys of `blocks` that `svgs` has no entry for, as the SCHEMATIC check does."""
    return tuple(block.key for block in blocks if block.key not in svgs)


def harness_drawing_source(doc: Doc, svgs: Mapping[str, str]) -> str:
    """Cable block pages (pdf-0020, pdf-0022); `""` for SYSTEM with no cable.

    A block with no SVG is left out: `check` reports it, and only intermediates show the page.
    """
    model, record, pages, _, _, _, _ = doc
    found = harness_runs(model, record.id, pages)
    if found is None:
        return ""
    if not found:
        return _no_drawings_page(doc, PageKind.HARNESS_DRAWING)
    blocks = [(block.line, svgs[block.key]) for block in found if block.key in svgs]
    return cable_page(doc, background(doc, PageKind.HARNESS_DRAWING, 0), blocks)
