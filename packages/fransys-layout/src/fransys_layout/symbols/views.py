"""One symbol turned to each allowed orientation and measured, as the core's `Turned` views."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from symdef import GridBox, from_divisions, measure

from fransys_layout.core.errors import CoreError
from fransys_layout.core.sym_values import PinTurn, Turned
from fransys_layout.core.values import Size

from ._grid import symdef_orientation, to_box, to_reach
from .slots import ink_boxes
from .text import label_sizes

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from symdef import Library

    from fransys_layout.core.values import Orientation

    from .shape import LibrarySymbol

__all__ = (
    "Ask",
    "Views",
    "symbol_views",
    "turned_view",
)


@dataclass(frozen=True, slots=True)
class Ask:
    """What to measure: the orientations, pin order, the text and its slot, and the extras.

    `order` lists the pin ids as the caller's `Sym.pins` run. `table` is a table made once,
    measured at each view and joined to its footprint; `strip` also gives each view its row
    footprint (the hull without the text slot). `marks` are the other slot strings, each slot measured
    around its string (TEXT-BOX-MEASURED), `inked` ones only listed in a view's texts. The text is measured at `text_height` G.
    """

    orientations: Sequence[Orientation]
    order: Sequence[str]
    text_slot: str
    text: str
    text_height: int
    strip: bool = False
    marks: Mapping[str, str] = field(default_factory=dict)
    inked: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Views:
    """The views of one symbol and its text's size upright and turned (symdef's `text_footprint`)."""

    views: Mapping[Orientation, Turned]
    label: Size


def _view(
    symbol: LibrarySymbol,
    library: Library,
    orient: Orientation,
    ask: Ask,
    height: float,
) -> Turned:
    """The view at `orient`."""
    turn = symdef_orientation(orient)
    bare = measure(symbol, turn, library, dict(ask.marks) or None, height)
    pitch = int(library.grid.wire_pitch)
    footprint = to_reach(bare.keepout, pitch)
    others = [box for name, box in bare.slots.items() if name != ask.text_slot]
    ink = to_reach(GridBox.union(bare.body, *others), pitch)
    ports = [bare.ports[p] for p in ask.order]
    pins = tuple(PinTurn(p.x, p.y, p.direction.name) for p in ports)
    shown = {name: text for name, text in {**ask.marks, **ask.inked}.items() if name != ask.text_slot}
    texts = tuple(ink_boxes(symbol, orient, shown, library, ask.text_height).values()) if shown else ()
    return Turned(to_box(bare.body), footprint, footprint, pins, ink if ask.strip else None, ink, texts)


def symbol_views(symbol: LibrarySymbol, library: Library, ask: Ask) -> Views:
    """`symbol` at each orientation `ask` names, its text measured in the text slot; none named measures the text alone."""
    if ask.orientations and "R0" not in ask.orientations:
        msg = "the orientations hold no R0; every symbol is drawn at R0 first"
        raise CoreError(msg)
    height = from_divisions(library.grid, ask.text_height)
    found = {o: _view(symbol, library, o, ask, height) for o in ask.orientations}
    none = Size(0, 0)
    upright = label_sizes(library, ask.text, ask.text_height) if ask.text_slot in {s.id for s in symbol.slots} else none
    return Views(found, upright)


def turned_view(symbol: LibrarySymbol, library: Library, orient: Orientation, order: Sequence[str] = ()) -> Turned:
    """`symbol` alone at `orient`: its body and the pins `order` names, no text."""
    ask = Ask(("R0", orient) if orient != "R0" else ("R0",), order, "", "", 1)
    return symbol_views(symbol, library, ask).views[orient]
