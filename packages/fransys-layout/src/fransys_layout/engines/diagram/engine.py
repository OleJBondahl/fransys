"""The diagram engine: one pass from a model to its placed block diagrams."""

from fransys_layout.engines.diagram.read import read_diagrams, read_findings, sheet_keys
from fransys_layout.engines.diagram.read.fit import place_fitted
from fransys_layout.engines.diagram.values import DiagramLayout
from fransys_layout.engines.overview.scene import scene_of
from fransys_layout.fix_text import finding
from fransys_layout.lint import lint_diagram
from fransys_layout.lint.codes import DIAGRAM_UNPLACED
lazy from fransys_layout.symbols import SymbolLibrary
lazy from fransys_model.kernel import Finding, Model, findings_sorted


def lay_out_diagrams(model: Model, library: SymbolLibrary) -> tuple[DiagramLayout, tuple[Finding, ...]]:
    """Return the placed diagram of every reading, and the lint and read findings.

    Pure. A reading that cannot be placed is absent and gets an ERROR finding naming its first box;
    the lint findings are ERRORs.
    """
    facts = read_diagrams(model, library)
    placed = [(f, place_fitted(model, library, f)) for f in facts]
    drawn = [(f, p) for f, p in placed if p is not None]
    lost = [
        finding(
            DIAGRAM_UNPLACED,
            [i for i in (f.scope, f.boxes[0].box) if i is not None],
            "A block-diagram reading cannot be placed, so its page has no positions.",
        )
        for f, p in placed
        if p is None
    ]
    lint = [lint_diagram(scene_of(f, s)) for f, p in drawn for s in p.sheets]
    found = (*(x for part in lint for x in part), *lost, *read_findings(model))
    ordered = findings_sorted(found, by_message=False)
    placed_diagrams = tuple(p for _, p in drawn)
    return DiagramLayout(diagrams=placed_diagrams, keys=sheet_keys(model, placed_diagrams)), ordered
