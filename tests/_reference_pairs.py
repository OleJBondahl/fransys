"""The plain reference pairs a laid model prints between two points that no conductor joins (R7398)."""

from fransys_model.derive import far_pins, terminals
from fransys_model.layout import LinkMarker, layout_of


def loose_pairs(model) -> list[tuple[str, str]]:
    """Each plain (no star) marker pair of `model` that is no conductor; a strip terminal's two ports are one point."""
    named = terminals(model)
    point = {i: t.function if t.name in ("internal", "external") else i for i, t in named.items()}
    marks = layout_of(model, LinkMarker)
    pairs = [(m.port, far) for m in marks.values() if m.star is None and point[m.port] != point[far := marks[m.partner].port]]
    ends = {point[a] for a, _ in pairs}
    wired = {(point[a], point[b]) for a, b in far_pins(model, [p for p in named if point[p] in ends])}
    return [(str(named[a].key), str(named[b].key)) for a, b in pairs if (point[a], point[b]) not in wired]
