"""The box of each lone stub, fitted to its text before placement (R318, MARKER-ANCHORS).

A stub is a marker symbol; symdef measures it once the text it will print is fitted into
its slot, and the core reserves that box. A text that fits the plain marker adds nothing.
"""

from typing import TYPE_CHECKING, cast

from electrical_symbols import MARKER_FACING
from fransys_layout.core import LONE_KINDS, MarkerBoxes, PinRef, marker_reach
from fransys_model.derive import (
    PowerKind,
    far_pins,
    port_power_kind,
    stub_far,
    stub_texts,
    target_lines,
)

from .placement_ids import pin_ports
from .placement_views import marker_boxes
from .placement_widest import widest_line, widest_place

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

    from electrical_symbols import Library
    from fransys_layout.core import Box, Orientation, PlacementProblem
    from fransys_model.kernel import Id, Model
    from fransys_model.vocab import Item, Terminal, Unit

    from .placement_kit import SymbolKit

__all__ = ["ARROW", "KINDS", "crowded_pins", "facing_views", "marker_boxes_value", "sized_stub_texts", "tag_boxes_value"]

#: The reference kind whose box is fitted to the widest line it can print (R350).
ARROW = "arrow"

#: Every reference kind but the tag, whose box is its line count's (`tag_boxes_value`); a kind with no fitted symbol gets the plain marker's box.
KINDS = (ARROW, *LONE_KINDS)

type Boxes = Mapping[tuple[PinRef | None, str], MarkerBoxes]
type StubLines = Mapping[tuple[PinRef, PinRef], tuple[int, ...]]
type StubTable = Mapping[tuple[int, int], Mapping[Orientation, Box]]


def facing_views() -> frozenset[Orientation]:
    """The marker views that lie above or below a pin."""
    up, down = (cast("Orientation", MARKER_FACING[side]) for side in "NS")
    mirrored = cast("Orientation", f"M{up}"), cast("Orientation", f"M{down}")
    return frozenset([up, down, *mirrored])


def sized_stub_texts(
    model: Model, unit: Id[Unit] | None, ends: Sequence[tuple[Id[Terminal], Id[Terminal], Id[Item] | None]], place: str, *, one_line: bool = False
) -> tuple[str, ...]:
    """`stub_texts` of `ends` as layout sizes them: `place` (`widest_place`, KI-1075) under each far end, as any PDF may cite it (R7141)."""
    return stub_texts(model, unit, ends, north=False, places=([place] * len(ends), one_line))


def _texts(model: Model, unit: Id[Unit] | None, ports: Sequence[Id[Terminal]], place: str, *, one_line: bool = False) -> list[str]:
    """The one text a stub at `ports` prints: a line for each conductor that leaves."""
    reach = far_pins(model, ports)
    fars = list(dict.fromkeys(far for _, far in reach))
    ends = [end for far in fars for end in stub_far(model, ports, [far])] if reach else stub_far(model, ports)[:1]
    lines = sized_stub_texts(model, unit, ends, place, one_line=one_line)
    return ["\n".join(lines)] if lines else []


def _lines(
    model: Model, unit: Id[Unit] | None, ports: Mapping[PinRef, list[Id[Terminal]]], pins: Mapping[PinRef, bool], place: str
) -> dict[tuple[PinRef, PinRef], list[str]]:
    """The line each conductor from a pin of `pins` to a far pin prints, by (near pin, far pin), one line where `pins` says so (R1597)."""
    pin_of = {port: pin for pin, names in ports.items() for port in names}
    found: dict[tuple[PinRef, PinRef], list[str]] = {}
    for near, crowded in pins.items():
        for far in dict.fromkeys(pin_of[f] for _, f in far_pins(model, ports.get(near, ())) if f in pin_of):
            found[near, far] = list(sized_stub_texts(model, unit, stub_far(model, ports[near], ports[far]), place, one_line=crowded))
    return found


def _sized(
    library: Library, texts: Mapping[tuple[PinRef, PinRef], list[str]], bundles: Iterable[frozenset[PinRef]]
) -> tuple[dict[str, Mapping[Orientation, Box]], StubLines, StubTable]:
    """Each line text's box, each conductor's line width, and the box by (widest width, line count) a pin's or a bundle's stub can reach."""
    fits = {text: marker_boxes(library, text) for lines in texts.values() for text in lines}
    widths = {text: box["R90"].h for text, box in fits.items()}
    lines = frozendict({k: tuple(widths[t] for t in v) for k, v in texts.items() if v})
    sample = {w: t for t, w in widths.items()}
    groups = [[t for (n, _), v in texts.items() if n in g for t in v] for g in (*({n} for n, _ in texts), *bundles)]
    sized = {(w, n): marker_boxes(library, "\n".join([sample[w]] * n)) for g in groups for w in {widths[t] for t in g} for n in range(1, len(g) + 1)}
    table = frozendict(sized)
    return fits, lines, table


def _boxes(wide: Mapping[Orientation, Box], kind: str, fitted: Mapping[Orientation, Box], library: Library) -> MarkerBoxes:
    """One kind's boxes at a pin: an arrow is the widest line, any other kind its fitted box."""
    return marker_reach(wide if kind == ARROW else fitted, library.grid.wire_pitch)


def tag_boxes_value(
    model: Model, kit: SymbolKit, unit_library: tuple[Id[Unit] | None, Library], largest: int = 0, far: int = 0
) -> tuple[Mapping[int, int], Mapping[int, MarkerBoxes]]:
    """The tag's line count by its other ends (up to `largest`) and its boxes by line count, `far` more lines for far pins: each the widest (R350)."""
    unit, library = unit_library
    wide = widest_line(model, kit, library, unit)
    lines = {k: len(target_lines(1, [str(i) for i in range(k)])) for k in range(1, largest + 1)}
    sized = {n: marker_boxes(library, "\n".join([wide] * n)) for n in range(1, max(lines.values(), default=1) + far + 1)}
    return frozendict(lines), frozendict({n: marker_reach(b, library.grid.wire_pitch) for n, b in sized.items()})


def crowded_pins(model: Model, kit: SymbolKit, unit_library: tuple[Id[Unit] | None, Library], part: PlacementProblem) -> frozenset[PinRef]:
    """The pins whose stub prints on one line: a neighbour stub on its side stands nearer than its two-line box is wide."""
    unit, library = unit_library
    ports, place = pin_ports(model, kit), widest_place(model, library)
    far = {near for near, _ in part.facts.far_ends} & ports.keys()
    stubs = {ref for ref in far if any(port_power_kind(model, p) is PowerKind.NONE for p in ports[ref])}  # else a power symbol
    found = set()
    for symbol in part.symbols:  # a mate prints its partner, so it counts even on a rail
        at = [(ref, q) for q in symbol.pins if (ref := PinRef(symbol.id, q.id)) in stubs or (q.mating and ref in far)]
        for ref, pin in at:
            apart = [abs(pin.dx - q.dx if pin.side in ("N", "S") else pin.dy - q.dy) for other, q in at if other != ref and q.side == pin.side]
            boxes = [marker_boxes(library, t)["R0"] for t in _texts(model, unit, ports[ref], place)]
            if apart and any(min(apart) < min(box.w, box.h) for box in boxes):
                found.add(ref)
    return frozenset(found)


def marker_boxes_value(
    model: Model,
    kit: SymbolKit,
    unit_library: tuple[Id[Unit] | None, Library, frozenset[PinRef]],  # the last: `crowded_pins`
    pins: Iterable[PinRef],
    bundles: Iterable[frozenset[PinRef]],
) -> tuple[Boxes, StubLines, StubTable]:
    """The core's marker sizes (R1597): each kind's boxes, each conductor's line width, and the box by (widest width, line count).

    `(None, kind)` is the kind's boxes at any pin; `(pin, kind)` a pin's own, a stub fitted to its text, the bound before
    the ledger exists. A line's width is its one-line turned box along the wire. A tag has none: `tag_boxes_value`.
    """
    unit, library, crowded = unit_library
    ports = pin_ports(model, kit)
    plain = marker_boxes(library)
    wide = marker_boxes(library, widest_line(model, kit, library, unit))
    pins = list(pins)
    place = widest_place(model, library)
    fits, lines, table = _sized(library, _lines(model, unit, ports, {p: p in crowded for p in pins}, place), bundles)
    found = {(None, kind): _boxes(wide, kind, plain, library) for kind in KINDS}
    for pin in set(pins):
        pin_text = _texts(model, unit, ports[pin], place, one_line=pin in crowded) if pin in ports else []
        for text in pin_text[:1]:
            fits[text] = fits.get(text) or marker_boxes(library, text)
            found.update({(pin, kind): _boxes(wide, kind, fits[text] if kind in LONE_KINDS else plain, library) for kind in KINDS if kind != ARROW})
    return frozendict(found), lines, table
