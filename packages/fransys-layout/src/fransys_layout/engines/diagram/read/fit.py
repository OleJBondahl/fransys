"""The diagram placer's marker loop: place, measure each cut marker's printed text, place again until none grows."""

from dataclasses import replace

from fransys_layout.engines.overview.compose import place_diagram
from fransys_layout.engines.overview.sizes import marker_reach
from fransys_layout.symbols import frame_cell
from fransys_model.derive import DiagramSheet
from fransys_model.derive.block_diagram import diagram_marker_text
from fransys_model.layout.tables import sheet_for
from fransys_model.vocab.enums import PageKind
lazy from fransys_layout.engines.overview.sheet_values import DiagramFacts, PlacedDiagram
lazy from fransys_layout.symbols import SymbolLibrary
lazy from fransys_model.kernel import Model


def _needs(model: Model, library: SymbolLibrary, facts: DiagramFacts, placed: PlacedDiagram) -> dict[int, int]:
    """Each cut line's widest marker reach once its marker prints the partner's cell, by line index."""
    page = sheet_for(model, PageKind.BLOCK_DIAGRAM)
    index = {(ln.cable, ln.a, ln.b): i for i, ln in enumerate(facts.lines)}
    by_ends = {(m.cable, m.a, m.b, s.number): m for s in placed.sheets for m in s.markers}
    need: dict[int, int] = {}
    for sheet in placed.sheets:
        for marker in sheet.markers:
            partner = by_ends[marker.cable, marker.a, marker.b, marker.at_sheet]
            column, row = frame_cell(library, page, partner.x, partner.y)
            text = diagram_marker_text(model, DiagramSheet(unit=placed.unit, number=sheet.number), marker.at_sheet, column, row)
            line = index[marker.cable, marker.a, marker.b]
            need[line] = max(need.get(line, 0), marker_reach(library, text))
    return need


def place_fitted(model: Model, library: SymbolLibrary, facts: DiagramFacts) -> PlacedDiagram | None:
    """`facts` placed with every cut marker's room measured from its printed text.

    A marker's reach only grows between rounds, so the loop ends when no text is wider than its room.
    """
    while (placed := place_diagram(facts)) is not None:
        need = _needs(model, library, facts, placed)
        if all(w <= facts.lines[i].marker_w for i, w in need.items()):
            return placed
        lines = tuple(replace(ln, marker_w=max(ln.marker_w, need.get(i, 0))) for i, ln in enumerate(facts.lines))
        facts = replace(facts, lines=lines)
    return None
