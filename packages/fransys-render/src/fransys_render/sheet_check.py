"""The title-block findings: no room, a label over its value, a field or the notice that misses."""

from dataclasses import replace
from typing import TYPE_CHECKING

from electrical_symbols import TITLE_BLOCK_MIN_BAND_MM, TITLE_BLOCK_MIN_WIDTH_MM
from fransys_model.derive import title_block_forms
lazy from fransys_model.kernel import Finding, findings_sorted

from ._sheet_draw import notice_room, title_rooms, title_symbol
from .codes import finding
from .title_text import notice_room_chars, notice_unfit, title_block_overflows

if TYPE_CHECKING:
    from collections.abc import Mapping

    from electrical_symbols import Library
    from fransys_model.derive import DocumentSheets, SheetFrame, Sizes
    from fransys_model.kernel import Id, Model
    from fransys_model.layout import SheetFormat
    from fransys_model.vocab import Document

__all__ = ["sheet_check"]


def _no_room(subject: Id[Document], name: str, frame: SheetFrame) -> Finding | None:
    if frame.band < TITLE_BLOCK_MIN_BAND_MM:
        short = f"title-block band {int(frame.band)}mm, under the required 20mm"
    elif frame.title_width < TITLE_BLOCK_MIN_WIDTH_MM:
        short = f"title block {frame.title_width:g}mm wide, under the required "
        short += f"{TITLE_BLOCK_MIN_WIDTH_MM:g}mm"
    else:
        return None
    return finding("TITLE_BLOCK_NO_ROOM", (subject,), f"sheet format {name!r}: {short}")


def _stack_overlap(subject: Id[Document], name: str, band: float, sizes: Sizes) -> Finding | None:
    """An ERROR when the band is under `sizes.title_band_mm`, where label and value clear."""
    if band >= sizes.title_band_mm:
        return None
    return finding(
        "TITLE_BLOCK_STACK_OVERLAP",
        (subject,),
        f"sheet format {name!r}: the title-block band is {band:g} mm and the text height "
        f"needs at least {sizes.title_band_mm:g} mm; use a sheet format whose title-block "
        "band is at least that height, or the house text height",
    )


_REMEDIES = {
    "page_title": "; shorten the d.group text or the fr.unit(title=) the page title prints, or its [words] entry",
    "scope": "; shorten the d.location text or the fr.unit(title=) the scope prints",
}


def _overflow(subject: Id[Document], field: str, where: str, shown: str) -> Finding:
    remedy = "; shorten that label's [words] entry" if field.startswith("label.") else _REMEDIES.get(field, "")
    return finding(
        "TITLE_BLOCK_TEXT_OVERFLOW",
        (subject,),
        f"{field} ({where}): {shown!r} does not fit its title-block cell, cut with '…'{remedy}",
    )


def _notice(subject: Id[Document], chars: int) -> Finding:
    return finding(
        "TITLE_BLOCK_NOTICE_OVERFLOW",
        (subject,),
        f"the notice does not fit the title block's notice cell, cut; the cell holds about {chars} characters; shorten fr.document(notice=...)",
    )


def _sheet_findings(
    model: Model, subject: Id[Document], listing: DocumentSheets, sheet: SheetFormat, library: Library
) -> tuple[list[Finding], int | None]:
    """One used sheet's findings over its own pages, and the notice cell's room in characters where the notice misses it."""
    frame = listing.frames[sheet.id]
    if (short := _no_room(subject, sheet.name, frame)) is not None:
        return [short], None
    sizes = listing.sizes
    block = title_symbol(frame, notice=bool(listing.notice))
    own = replace(listing, pages=tuple(page for page in listing.pages if page.sheet.id == sheet.id))
    found = title_block_overflows(title_block_forms(model, subject, own), own, title_rooms(block), font=library.font)
    findings = [_overflow(subject, o.field, o.where, o.shown) for o in found]
    if (stack := _stack_overlap(subject, sheet.name, frame.band, sizes)) is not None:
        findings.append(stack)
    width, capacity = notice_room(block, sizes)
    if listing.notice and notice_unfit(listing.notice, font=library.font, width_mm=width, font_mm=sizes.label, capacity=capacity):
        return findings, notice_room_chars(width, font=library.font, font_mm=sizes.label, capacity=capacity)
    return findings, None


def sheet_check(model: Model, listings: Mapping[Id[Document], DocumentSheets], library: Library) -> tuple[Finding, ...]:
    """Every title-block problem of every `Document`, sorted (render-0019).

    `listings` is `derive.document_sheets_of(model)`, the values `sheets` draws from.

    The codes: `TITLE_BLOCK_NO_ROOM`, `TITLE_BLOCK_STACK_OVERLAP`, `TITLE_BLOCK_TEXT_OVERFLOW` and
    `TITLE_BLOCK_NOTICE_OVERFLOW`.

    The notice finding names the first document whose notice misses its cell, as it always has.
    Pure.
    """
    found: list[Finding] = []
    notice: Finding | None = None
    for subject, listing in listings.items():
        for sheet in {page.sheet.id: page.sheet for page in listing.pages}.values():
            findings, chars = _sheet_findings(model, subject, listing, sheet, library)
            found.extend(findings)
            if chars is not None and notice is None:
                notice = _notice(subject, chars)
    if notice is not None:
        found.append(notice)
    return findings_sorted(dict.fromkeys(found))
