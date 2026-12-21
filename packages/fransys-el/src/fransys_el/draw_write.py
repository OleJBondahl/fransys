"""`write_layout_drawn`: `write_layout` plus the set's page drawings, from the same layout (F7).

The model is written exactly as `write_layout` writes it. The drawings are built beside it from
the layout and the pages that write produced, read back by number from the drawing set.
"""

from typing import TYPE_CHECKING

from fransys_model.layout import LinkMarker, Page, layout_of

from .draw_layout import draw_set
from .write import write_layout
from .write_pages import SetPlace, Written, drawing_set

if TYPE_CHECKING:
    from electrical_symbols import Library
    from fransys_layout.core import CoreLayout, PlacementProblem
    from fransys_layout.drawing import Drawing
    from fransys_model.kernel import Finding, Id, Model
    from fransys_model.vocab import Unit

    from .placement_kit import SymbolKit

__all__ = ["write_layout_drawn"]


def write_layout_drawn(  # noqa: PLR0913 - `write_layout`'s inputs [internal builder of a public call, kept by decision 0414, KI-044]
    model: Model,
    unit: Id[Unit] | None,
    layout: CoreLayout,
    problem: PlacementProblem,
    kit: SymbolKit,
    *,
    library: Library,
    where: SetPlace | None = None,
) -> tuple[Model, tuple[Finding, ...], dict[Id[Page], Drawing], tuple[LinkMarker, ...], bool]:
    """`write_layout`'s model and findings; the set's drawings without markers; its markers; whether the output steps were skipped.

    Finish them with `draw_layout.finish_drawings` once every set is written.
    """
    where = where or SetPlace()
    laid, found, skipped = write_layout(
        model,
        unit,
        layout,
        problem,
        kit,
        library=library,
        where=where,
    )
    owner = drawing_set(where)
    pages = {p.number: p for p in layout_of(laid, Page).values() if p.drawing_set == owner.id}
    written = Written(model, layout, problem, kit, library, pages, owner, unit)
    ids = {p.id for p in pages.values()}
    markers = tuple(m for m in layout_of(laid, LinkMarker).values() if m.page in ids)  # the records `write_layout` put into `laid`
    return laid, found, draw_set(written), markers, skipped
