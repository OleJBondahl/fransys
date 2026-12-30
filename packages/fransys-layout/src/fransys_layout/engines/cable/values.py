"""The cable engine's placed values: a block's geometry in G, as the placer lays it out."""

from decimal import Decimal
from typing import Any

from fransys_layout.core.values import Box
from fransys_layout.geometry import Point
from fransys_model.kernel import Id, value


@value
class CorePlace:
    """One place of a wide cell: the core that lands there and the centre x of the place."""

    core: Id[Any]
    x: int


@value
class PlacedCell:
    """One pin cell: its port, its centre x, whether a core lands and where each core lands.

    A cell is one pitch wide per core; `landings` pairs each core with the centre x of its
    place, in core-key order. `x` is the centre of the whole cell.
    """

    port: Id[Any]
    x: int
    width: int
    landed: bool
    marking: str
    landings: tuple[CorePlace, ...] = ()


@value
class PlacedEnd:
    """One end box placed in the block, top row or bottom row, with its cells left to right."""

    item: Id[Any]
    top: bool
    blank: bool
    label: str
    x: int
    y: int
    width: int
    height: int
    cells: tuple[PlacedCell, ...]


@value
class PlacedWire:
    """One core: a run from `end_a`'s box to the cable box, one from it to `end_b`'s; its text.

    The runs stop at the closed cable box's edges; `text_x` is the text's centre, on the axis.
    """

    conductor: Id[Any]
    run_a: tuple[Point, ...]
    run_b: tuple[Point, ...]
    text_x: int
    text_y: int
    text: str
    link: bool
    open: bool = False


@value
class PlacedCable:
    """One cable's box in the block: the cable, whether it is by others, and the box."""

    cable: Id[Any]
    external: bool
    heading: str
    box: Box


@value
class PlacedBracket:
    """One pair bracket: its line over its two cores' texts with a tick down each (`run`), and its label's centre.

    `label_x` is a Decimal: the two texts may stand an odd distance apart, so the middle can be a half unit (R4261).
    """

    label: str
    run: tuple[Point, ...]
    label_x: Decimal
    label_y: int


@value
class PlacedBlock:
    """One block's geometry in G from its top-left corner; `frames` are the harness's dashed boxes, one per drawn part."""

    subject: Id[Any]
    unit: Id[Any] | None
    width: int
    height: int
    pitch: int
    boxes: tuple[PlacedCable, ...]
    frames: tuple[Box, ...]
    harness_label: str | None
    ends: tuple[PlacedEnd, ...]
    wires: tuple[PlacedWire, ...]
    brackets: tuple[PlacedBracket, ...]


@value
class CableLayout:
    """Every cable block the engine could draw whole, by `cable_block_key`, in the reader's order.

    A block it cannot draw is absent, and the pdf check stops an export that asks for it.
    """

    blocks: frozendict[str, PlacedBlock]
