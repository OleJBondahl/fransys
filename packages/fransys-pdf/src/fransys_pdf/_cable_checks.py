"""What `check` says of a document's cable blocks (pdf-0022): a missing SVG, a block too big, a part line too long.

Both are `DOCUMENT_NO_DRAWINGS` messages, as a missing schematic page key is. A block is measured
in grid units, so no mm conversion lives here: `content_extent` turns the page body into the
block's own grid, the one place sheet millimetres become grid units.
"""

from decimal import Decimal
from typing import TYPE_CHECKING

from fransys_model.derive import (
    cable_block_sizes,
    printed_designation,
    sizes_of,
)
from fransys_model.derive.cable_drawing import cable_block_key, drawn_blocks
from fransys_model.derive.drawing_text import content_extent

from ._drawings import block_missing_keys

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from fransys_model.derive import CableBlockRef
    from fransys_model.kernel import Model

    type CableSizes = Mapping[str, tuple[int, int]]  # (width, height) in G
    type Wrap = Callable[..., tuple[str, ...]]  # (text, width_mm=, font_mm=) -> its lines
    type Measures = tuple[CableSizes, Wrap]  # what only the build can tell of a block


_BAND_LINES = 2  # the lines of body text the 11 mm band holds


def _block_names(model: Model) -> dict[str, str]:
    """Each drawn block's key to the designation its harness or cable prints."""
    return {cable_block_key(unit, subject): printed_designation(model, subject, unit=unit) for unit, subject in drawn_blocks(model)}


def _block_message(names: Mapping[str, str], key: str, rest: str) -> str:
    return f"HARNESS_DRAWING: block {names[key]} {rest}"


def _too_big_messages(model: Model, blocks: tuple[CableBlockRef, ...], laid: CableSizes, body_mm: tuple[float, float]) -> list[str]:
    """One message per block wider or taller than the document's page body.

    The block is scaled by its own sheet; the body is the document's sheet minus the run's frame.
    """
    width_mm, height_mm = (Decimal(str(mm)) for mm in body_mm)
    sizes = cable_block_sizes(model, laid)
    names = _block_names(model)
    messages = []
    for block in blocks:
        found = sizes.get(block.key)
        if found is None:
            continue
        per_division = found.mm_per_division
        room = (content_extent(width_mm, per_division), content_extent(height_mm, per_division))
        if found.width > room[0] or found.height > room[1]:
            size = f"{found.width} x {found.height} G, the page body holds {room[0]} x {room[1]} G"
            messages.append(_block_message(names, block.key, f"is {size}: split it over two d.harness(...) calls"))
    return messages


def long_part_messages(model: Model, blocks: tuple[CableBlockRef, ...], width_mm: float, wrap: Wrap) -> list[str]:
    """One message per part line that does not fit its band, two lines of the page's width."""
    names = _block_names(model)
    font_mm = sizes_of(model).body
    return [
        _block_message(names, block.key, "has a part line longer than two lines: shorten its part's description")
        for block in blocks
        if len(wrap(block.line, width_mm=width_mm, font_mm=font_mm)) > _BAND_LINES
    ]


def harness_block_messages(
    model: Model,
    blocks: tuple[CableBlockRef, ...],
    svgs: Mapping[str, str],
    measures: Measures,
    body_mm: tuple[float, float],
) -> list[str]:
    """The `HARNESS_DRAWING` messages of `blocks`: no SVG, too big for the page body `body_mm`, or a part line too long."""
    messages = []
    if missing := block_missing_keys(blocks, svgs):
        names = _block_names(model)
        messages.append(f"HARNESS_DRAWING: missing drawing for {', '.join(names[key] for key in missing)}")
    laid, wrap = measures
    return messages + _too_big_messages(model, blocks, laid, body_mm) + long_part_messages(model, blocks, body_mm[0], wrap)
