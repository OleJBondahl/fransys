"""The cable engine's reader values: the facts of one block the placer reads."""

from typing import Any

from fransys_model.derive.cable_drawing import DrawnBracket, PairRoom
from fransys_model.kernel import Id, value


@value
class CoreFacts:
    """One core: its key (core number), conductor, its two ports (`end_a` first), text width.

    `link` is a row link, drawn at the row. An `open` core's `conductor` is its facet, and
    `end_a` and `end_b` are the port that holds its place (`landed`: its landing, else a place).
    """

    key: int
    conductor: Id[Any]
    end_a: Id[Any]
    end_b: Id[Any]
    text_width: int
    text: str
    link: bool = False
    open: bool = False
    landed: bool = True


@value
class CableFacts:
    """The block's one cable: whether it is by others, its heading width, its cores in order."""

    cable: Id[Any]
    external: bool
    heading_width: int
    heading: str
    cores: tuple[CoreFacts, ...]


@value
class PinFacts:
    """One drawn pin of an end, in drawing order: its port, landed or free, its marking's width.

    `cores` are the conductors landing on it in core-key order, one place each.
    """

    port: Id[Any]
    landed: bool
    marking_width: int
    marking: str
    cores: tuple[Id[Any], ...] = ()

    @property
    def places(self) -> int:
        """The cell's width in pitches: one per core, one for a free pin."""
        return max(1, len(self.cores))


@value
class EndFacts:
    """One end item: blank, its label's width and its drawn pins."""

    item: Id[Any]
    blank: bool
    label_width: int
    label: str
    pins: tuple[PinFacts, ...]

    @property
    def places(self) -> int:
        """The box's width in pitches: the places of its pins."""
        return sum(pin.places for pin in self.pins)


@value
class BlockFacts:
    """What the reader hands the placer for one drawable block.

    `cables` run by designation, then `wires`; `cores` is both, cables' first.
    `harness_width` is None when the subject is a cable (no dashed box).
    """

    subject: Id[Any]
    scope: Id[Any] | None
    text_height: int
    turn_penalty: int
    crossing_penalty: int
    pad: int
    end_row: int  # in G: an end box's height and the band between it and the cable box
    box_least: int  # in G: the cable box's least height
    cables: tuple[CableFacts, ...]
    top: tuple[EndFacts, ...]
    bottom: tuple[EndFacts, ...]
    harness_width: int | None = None
    harness_label: str | None = None
    wires: tuple[CoreFacts, ...] = ()
    brackets: tuple[DrawnBracket, ...] = ()
    bracket_zone: PairRoom | None = None  # where the brackets stand under a box's heading; None with no bracket
    name: str = ""  # the subject's printed designation, for a finding

    @property
    def bracket_room(self) -> int:
        """The height above the rows a bracket and its label take: 0 with no bracket."""
        return 0 if self.bracket_zone is None else self.bracket_zone.room

    @property
    def cores(self) -> tuple[CoreFacts, ...]:
        """Every core of the block: the cables' cores in print order, then the single wires."""
        return (*(core for cable in self.cables for core in cable.cores), *self.wires)
