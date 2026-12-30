"""The diagram placer's marker loop: place, measure each cut marker's printed text, place again until none grows."""

from dataclasses import replace

from fransys_layout.engines.overview.compose import place_diagram
from fransys_layout.engines.overview.sizes import marker_reach
from fransys_layout.symbols import frame_cell
from fransys_model.derive import DiagramSheet, svg_keys
from fransys_model.derive.block_diagram import diagram_marker_text
from fransys_model.layout import sheet_for
from fransys_model.vocab import PageKind
lazy from fransys_layout.engines.overview.sheet_values import DiagramFacts, PlacedDiagram
lazy from fransys_layout.symbols import SymbolLibrary
lazy from fransys_model.kernel import Model


def _texted(model: Model, library: SymbolLibrary, placed: PlacedDiagram) -> PlacedDiagram:
    """`placed` with every cut marker carrying the texts it prints: its partner's cell, in each reading document's pages."""
    page = sheet_for(model, PageKind.BLOCK_DIAGRAM)
    cells = {(m.cable, m.a, m.b, s.number): frame_cell(library, page, m.x, m.y) for s in placed.sheets for m in s.markers}
    sheets = []
    for sheet in placed.sheets:
        own = DiagramSheet(reading=placed.unit, number=sheet.number)
        readers = svg_keys(model, own)
        partners = ((m, cells[m.cable, m.a, m.b, m.at_sheet]) for m in sheet.markers)
        markers = tuple(replace(m, texts=tuple(diagram_marker_text(model, d, own, m.at_sheet, c) for d in readers)) for m, c in partners)
        sheets.append(replace(sheet, markers=markers))
    return replace(placed, sheets=tuple(sheets))


def _needs(library: SymbolLibrary, facts: DiagramFacts, placed: PlacedDiagram) -> dict[int, int]:
    """Each cut line's widest marker reach over every document's text of its markers, by line index."""
    index = {(ln.cable, ln.a, ln.b): i for i, ln in enumerate(facts.lines)}
    need: dict[int, int] = {}
    for marker in (m for sheet in placed.sheets for m in sheet.markers):
        line = index[marker.cable, marker.a, marker.b]
        need[line] = max(need.get(line, 0), *(marker_reach(library, text) for text in marker.texts))
    return need


def place_fitted(model: Model, library: SymbolLibrary, facts: DiagramFacts) -> PlacedDiagram | None:
    """`facts` placed with every cut marker's room measured from its widest printed text.

    A marker's reach only grows between rounds, so the loop ends when no text is wider than its room.
    """
    while (drawn := place_diagram(facts)) is not None:
        placed = _texted(model, library, drawn)
        need = _needs(library, facts, placed)
        if all(w <= facts.lines[i].marker_w for i, w in need.items()):
            return placed
        lines = tuple(replace(ln, marker_w=max(ln.marker_w, need.get(i, 0))) for i, ln in enumerate(facts.lines))
        facts = replace(facts, lines=lines)
    return None
