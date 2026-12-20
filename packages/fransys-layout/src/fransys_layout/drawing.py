"""The drawn values: what render draws from, in layout units (one G is eight; an A3 page is 1312 wide), with every string final (SW5, layout-0315).

A `Drawing` is one page's things; a `Style` the pens and sizes. Each is a
frozen dataclass of numbers, strings and tuples, so `fransys_layout.core.to_plain` and `from_plain`
give its JSON form. Imports the standard library and the core's plain values only.
"""

from dataclasses import dataclass
from typing import Literal

lazy from .core.values import XY, Box, Orientation, RowTerm, Size
lazy from .drawing_reads import (
    SlotText,
    fill_percent,
    page_texts,
    struck_texts,
    text_overlaps,
    wire_bends,
    wire_crossings,
    wire_length,
)
lazy from .geometry.adapter import built_symbol, port_points

__all__ = (
    "Corner",
    "Drawing",
    "DrawnOutline",
    "DrawnRow",
    "DrawnSymbol",
    "DrawnText",
    "DrawnWire",
    "RowTerm",
    "SlotText",
    "Style",
    "built_symbol",
    "fill_percent",
    "page_texts",
    "port_points",
    "struck_texts",
    "text_overlaps",
    "wire_bends",
    "wire_crossings",
    "wire_length",
)

Corner = Literal["NW", "NE", "SW", "SE"]


@dataclass(frozen=True, slots=True)
class DrawnText:
    """One text: its final string, its box in layout units and the corner of the box it is anchored by.

    `owner` is the id of the drawn item the text annotates, `None` for a free text. `turned` is a text that reads bottom-up in a box
    already turned (its width the text's thickness); its `anchor` corner is where symdef starts the text. `link` is the label of the
    destination the text jumps to when clicked, `None` for a text that links nowhere. `data` is its ordered `data-*` pairs.
    """

    text: str
    box: Box
    kind: str
    anchor: Corner
    owner: str | None = None
    turned: bool = False
    link: str | None = None
    data: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True, slots=True)
class DrawnSymbol:
    """A library symbol at (x, y) in layout units, turned to `orient`.

    `stretch` is (axis, length) pairs, `offsets` (port id, units along the stretch axis) pairs,
    `sides` (box port id, `n` or `s`) pairs, `leads` the ports whose bound leads draw (none:
    no bound lead), `n` the rows of a table symbol, `poles` the pole count (the symbol repeated that many times), `slots` (slot id,
    string) pairs, `texts` the rows of cell strings that size a box or a table (empty for a
    plain library symbol). A marker is a DrawnSymbol too.
    `kind`, `data` and `title` are the page SVG identity: class, ordered `data-*` pairs, first-child title; core and render ignore them.
    `outline` is the body box in layout units on the page, absolute: the box the core placed, or the
    symbol's own body at its origin; `None` when the producer knew no body. `ports` and `net`
    are identity strings with no meaning to the core or to render: the ports the symbol draws,
    and the net a marker stands for. `slot_ink` is the page box of each string in `slots`, measured from
    the string (TEXT-BOX-MEASURED): the box the overlap and page checks read. `turn` reads a box's
    markings bottom-up.
    """

    id: str
    key: str
    x: int
    y: int
    orient: Orientation
    slots: tuple[tuple[str, str], ...] = ()
    stretch: tuple[tuple[str, int], ...] = ()
    offsets: tuple[tuple[str, int], ...] = ()
    sides: tuple[tuple[str, str], ...] = ()
    leads: tuple[str, ...] = ()
    n: int = 1
    poles: int = 1
    muted: bool = False
    tint: str | None = None
    texts: tuple[tuple[str, ...], ...] = ()
    outline: Box | None = None
    ports: tuple[str, ...] = ()
    net: str = ""
    slot_ink: tuple[tuple[str, Box], ...] = ()
    turn: bool = False
    kind: str = ""
    data: tuple[tuple[str, str], ...] = ()
    title: str = ""


@dataclass(frozen=True, slots=True)
class DrawnWire:
    """One polyline in the library wire style `style`; `lanes` above one is a bundle.

    `net` is the identity string of the net it draws; render ignores it.
    """

    id: str
    points: tuple[XY, ...]
    style: str
    lanes: int = 1
    net: str = ""
    kind: str = ""
    data: tuple[tuple[str, str], ...] = ()
    title: str = ""


@dataclass(frozen=True, slots=True)
class DrawnOutline:
    """A closed outline of library style `key` through `points`, with an optional label."""

    id: str
    key: str
    points: tuple[XY, ...]
    label: DrawnText | None
    kind: str = ""
    data: tuple[tuple[str, str], ...] = ()
    title: str = ""


@dataclass(frozen=True, slots=True)
class DrawnRow:
    """One placed row of a page: the model ids of its items, its measured height and width in layout units and the term that set its height.

    `devices` are the item ids as text (the kernel's `render_id`, as `DrawnSymbol.id` is), each item once, in the order the row's finding names them.
    `height`, `width` and `term` are the figures PAGE_OVERFLOW and WIDER_THAN_PAGE read (R1939); `term` is the term of `row_term`'s reach.
    """

    devices: tuple[str, ...]
    height: int
    width: int
    term: RowTerm


@dataclass(frozen=True, slots=True)
class Drawing:
    """One page: its area in layout units, the things drawn on it, its placed rows and the library version they name."""

    area: Size
    symbols: tuple[DrawnSymbol, ...]
    wires: tuple[DrawnWire, ...]
    texts: tuple[DrawnText, ...]
    outlines: tuple[DrawnOutline, ...]
    library_version: str
    rows: tuple[DrawnRow, ...] = ()


@dataclass(frozen=True, slots=True)
class Style:
    """Pens, sizes and the grid: everything `svg` needs that a `Drawing` does not carry.

    `muted_colour` draws a not-installed thing.
    `label_height_mm` and `label_family` are the label text's capital height and font family.
    `dashes` are (id, lengths in mm) pairs in the model's order (no sort).
    `module_mm` is one module (M).
    """

    label_height_mm: float
    label_family: str
    dashes: tuple[tuple[str, tuple[float, ...]], ...]
    line_thin_mm: float
    line_thick_mm: float
    line_rule_mm: float
    muted_colour: str
    module_mm: float
    wiring_grid: int
    g_per_module: int
