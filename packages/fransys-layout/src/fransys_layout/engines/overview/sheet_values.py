"""The diagram engine's values: the reader's facts of a reading and the placer's geometry."""

from typing import Any

from fransys_layout.geometry import Direction, Point
from fransys_model.kernel import Id, value

Ident = Id[Any]  # a box subject (a unit instance or an item) or a cable item


@value
class BoxFacts:
    """One box: its subject, the width of each text line it prints, and whether it is dashed."""

    box: Ident
    texts: tuple[str, ...]
    text_widths: tuple[int, ...]
    dashed: bool


@value
class LineFacts:
    """One line `(cable, a, b)`: its label's width, the text width of each end's tab, if any, and the reach of its cut markers."""

    cable: Ident
    a: Ident
    b: Ident
    label: str
    label_width: int
    tab_a: int | None
    tab_b: int | None
    marker_w: int
    tab_a_text: str | None
    tab_b_text: str | None


@value
class DiagramFacts:
    """One reading's diagram to place: boxes in text order, lines in line order, the sheet in G.

    `column` stands in one column, `left` lists its left neighbours; `row_height`, when set, is
    each column box's least height; `share_tracks` lets disjoint same-column lines share a track.
    """

    scope: Ident | None
    boxes: tuple[BoxFacts, ...]
    lines: tuple[LineFacts, ...]
    text_height: int
    turn_penalty: int
    crossing_penalty: int
    row_gap: int  # between two boxes of a column
    track_pitch: int  # between two tracks of a channel
    page_pad: int  # clear space between the frame line and a page's ink
    width: int
    height: int
    column: tuple[Ident, ...] = ()
    left: tuple[Ident, ...] = ()
    row_height: int | None = None
    share_tracks: bool = False
    nest_same: bool = False  # same-column ends and tracks nest (layout-0201)


@value
class DiagramTab:
    """A tab outside a box edge: the line's cable, the edge, the centre `y`, its text's width."""

    cable: Ident
    side: Direction
    y: int
    text: str
    text_width: int


@value
class DiagramBox:
    """A box in G from the sheet's content corner; `tabs` are in the order they were placed."""

    box: Ident
    dashed: bool
    texts: tuple[str, ...]
    x: int
    y: int
    width: int
    height: int
    tabs: tuple[DiagramTab, ...]


@value
class DiagramLine:
    """A line on one sheet; its identity is `(cable, a, b)`.

    `points` start at the box that lies on this sheet. A line cut between sheets is one
    `DiagramLine` per sheet, each ending at its marker. `text_x`, `text_y` is the label's centre.
    """

    cable: Ident
    a: Ident
    b: Ident
    label: str
    points: tuple[Point, ...]
    text_x: int
    text_y: int


@value
class PlacedMarker:
    """The marker ending a cut line's half: the line's identity, the other sheet, its place, the side its flag points to."""

    cable: Ident
    a: Ident
    b: Ident
    at_sheet: int
    x: int
    y: int
    facing: Direction


@value
class PlacedText:
    """A free text on a sheet, by its owner: the top-left corner and the size it fills."""

    owner: Ident
    x: int
    y: int
    width: int
    height: int


@value
class PlacedSheet:
    """One sheet of a diagram, numbered from 1 left to right; `texts` are the free texts."""

    number: int
    boxes: tuple[DiagramBox, ...]
    lines: tuple[DiagramLine, ...]
    markers: tuple[PlacedMarker, ...]
    texts: tuple[PlacedText, ...] = ()


@value
class PlacedDiagram:
    """The placed diagram of one reading (`unit`, `None` for the system)."""

    unit: Ident | None
    sheets: tuple[PlacedSheet, ...]
