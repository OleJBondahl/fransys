"""Cable engine, pair brackets: each stands in the pair room under its cable box's heading (CC10)."""

from decimal import Decimal
lazy from collections.abc import Sequence

from fransys_layout.engines.cable.values import PlacedBracket, PlacedCable, PlacedWire
from fransys_layout.geometry import Point
lazy from fransys_layout.engines.cable.read.values import BlockFacts


def place_brackets(facts: BlockFacts, boxes: Sequence[PlacedCable], wires: Sequence[PlacedWire]) -> tuple[PlacedBracket, ...]:
    """Each bracket over the texts of its two cores, in the zone below its cable box's top; its label centred between them."""
    zone = facts.bracket_zone
    if zone is None:
        return ()
    tops = {placed.cable: placed.box.y for placed in boxes}
    xs = {wire.conductor: wire.text_x for wire in wires}
    found = []
    for one in facts.brackets:
        a, b, top = xs[one.core_a], xs[one.core_b], tops[one.cable]
        run = (Point(x=a, y=top + zone.tick), Point(x=a, y=top + zone.line), Point(x=b, y=top + zone.line), Point(x=b, y=top + zone.tick))
        found.append(PlacedBracket(label=one.label, run=run, label_x=Decimal(a + b) / 2, label_y=top + zone.label))
    return tuple(found)
