"""The cable engine: one pass from a model to its cable drawing blocks."""

from typing import TYPE_CHECKING

from fransys_layout.engines.cable.place import place_block
from fransys_layout.engines.cable.read import block_key, read_blocks
from fransys_layout.engines.cable.values import CableLayout
from fransys_layout.fix_text import finding
from fransys_layout.lint.codes import CABLE_UNPLACED

if TYPE_CHECKING:
    from fransys_layout.symbols import SymbolLibrary
    from fransys_model.kernel import Finding, Model


def lay_out_cables(model: Model, library: SymbolLibrary) -> tuple[CableLayout, tuple[Finding, ...]]:
    """Return every cable block of `model` that `block_drawn` admits and whose lower band routes, and the findings.

    Pure. Blocks stand in the reader's order. A block the placer cannot place is absent and gets an
    ERROR finding naming its subject, so no export misses its page unannounced. Each block is
    page-less, in G from its top-left corner.
    """
    placed = [(facts, place_block(facts)) for facts in read_blocks(model, library)]
    lost = tuple(
        finding(CABLE_UNPLACED, [i for i in (f.scope, f.subject) if i is not None], "A cable block cannot be placed, so its drawing has no page.")
        for f, b in placed
        if b is None
    )
    return CableLayout(blocks=frozendict({block_key(b): b for _, b in placed if b is not None})), lost
