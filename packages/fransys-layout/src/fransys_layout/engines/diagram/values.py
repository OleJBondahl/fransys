"""The diagram engine's result: every reading's placed diagram, as one value (layout-0409)."""

from fransys_layout.engines.overview.sheet_values import Ident, PlacedDiagram, PlacedSheet
from fransys_layout.engines.overview.sizes import TAB_PAD, TEXT_LEAD, TEXT_PAD
from fransys_layout.geometry import LayoutError
from fransys_model.kernel import value


def _check_markers(sheet: PlacedSheet) -> None:
    """Refuse a sheet with a marker that has no line of the same cable and ends."""
    lines = {(line.cable, line.a, line.b) for line in sheet.lines}
    for marker in sheet.markers:
        if (marker.cable, marker.a, marker.b) not in lines:
            msg = f"sheet {sheet.number} has a marker with no line of the same cable and ends"
            raise LayoutError(msg)


@value
class DiagramLayout:
    """The placed diagram of each reading that could be drawn, in the engine's order.

    A reading that cannot be placed is absent. Every marker has a line of its cable and ends.
    `keys` are each sheet's `svg_keys`, parallel to `sheet_places`. The pads, in G, are what render draws with.
    """

    diagrams: tuple[PlacedDiagram, ...]
    keys: tuple[tuple[str, ...], ...]
    text_pad: int = TEXT_PAD
    text_lead: int = TEXT_LEAD
    tab_pad: int = TAB_PAD

    def __post_init__(self) -> None:
        """Check every sheet's markers and that each sheet has its key."""
        if len(self.keys) != len(self.sheet_places()):
            msg = "a diagram layout needs one key per sheet"
            raise LayoutError(msg)
        for diagram in self.diagrams:
            for sheet in diagram.sheets:
                _check_markers(sheet)

    def sheet_places(self) -> tuple[tuple[Ident | None, int], ...]:
        """`(reading, number)` of every sheet, in the engine's order."""
        return tuple((d.unit, s.number) for d in self.diagrams for s in d.sheets)
