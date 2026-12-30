"""Diagram engine, reading: the model's block-diagram facts to facts and findings.

The only place, with `write/`, where the diagram engine meets the model vocabulary.
"""

from fransys_layout.engines.diagram.read.facts import diagram_reading
from fransys_layout.engines.diagram.read.findings import reading_findings
from fransys_model.derive import DiagramSheet, diagram_readings, svg_keys
lazy from fransys_layout.engines.overview.sheet_values import DiagramFacts, PlacedDiagram
lazy from fransys_layout.symbols import SymbolLibrary
lazy from fransys_model.kernel import Finding, Model, findings_sorted

__all__ = ("read_diagrams", "read_findings", "sheet_keys")


def read_diagrams(model: Model, library: SymbolLibrary) -> tuple[DiagramFacts, ...]:
    """One `DiagramFacts` per reading that has a line: the system first, then each unit instance."""
    found = (diagram_reading(model, unit, library) for unit in diagram_readings(model))
    return tuple(facts for facts in found if facts is not None)


def read_findings(model: Model) -> tuple[Finding, ...]:
    """The diagram findings of every reading, system and units, sorted by code and subjects."""
    found = (finding for unit in diagram_readings(model) for finding in reading_findings(model, unit))
    return findings_sorted(found, by_message=False)


def sheet_keys(model: Model, diagrams: tuple[PlacedDiagram, ...]) -> tuple[tuple[str, ...], ...]:
    """The `svg_keys` of every sheet of `diagrams`, in the engine's order."""
    sheets = (DiagramSheet(reading=d.unit, number=s.number) for d in diagrams for s in d.sheets)
    return tuple(tuple(svg_keys(model, sheet).values()) for sheet in sheets)
