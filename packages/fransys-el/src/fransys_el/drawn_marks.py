"""The wire markings of the finished drawings: each wire's colour and size on its pin's own lead or a run between dots.

It asks `derive.wire_marking` for every text and `fransys_layout.core.place_marks` for every spot.
A text stands only where every wire and cable core it speaks for prints it: a pin's lead for those it carries.
"""

from collections import defaultdict
from dataclasses import replace
from typing import TYPE_CHECKING, NamedTuple

from fransys_layout.core import Box, MarkPage, Size, dot_runs, pin_leads, place_marks, wire_pieces
from fransys_layout.drawing import DrawnSymbol, page_texts, port_points
from fransys_layout.symbols import ink_boxes, library_symbol, text_room_on
from fransys_model.derive import conductor_ends, junction_at, port_designation
from fransys_model.derive.order import in_place_order
from fransys_model.kernel import natural_sorted
from fransys_model.layout import Page, layout_of, sheet_format_of

from .drawn_finding import drawn_finding
from .drawn_identity import inked
from .drawn_ids import symbol_id
from .drawn_netlist import is_marker, page_part, pin_owner
from .drawn_printed import carried, open_points, wire_texts
from .placement_joins import node_joins

if TYPE_CHECKING:
    from collections.abc import Mapping

    from electrical_symbols import Library
    from fransys_layout.core import Lead, Options
    from fransys_layout.drawing import Drawing
    from fransys_model.kernel import Finding, Id, Model
    from fransys_model.vocab import Conductor, Terminal

    from .drawn_netlist import PagePart
    from .placement_kit import SymbolKit

__all__ = ["mark_wires"]

_KEY, _SLOT = "wire-marking", "mark"

type _XY = tuple[int, int]
type _Key = tuple[Id[Conductor], _XY]  # a wire and the drawn piece that reaches its pins
type _Pins = Mapping[_XY, Mapping[Id[Terminal], None]]
type _Wires = Mapping[Id[Terminal], Mapping[Id[Conductor], str | None]]


class _Env(NamedTuple):
    """What every page's markings share: each node's wires and each port's own, each symbol's ports by pin name, the values."""

    wires: _Wires
    listed: _Wires
    by: Mapping[str, Mapping[str, Id[Terminal]]]
    options: Options
    library: Library


def _pins(model: Model, drawing: Drawing, env: _Env) -> _Pins:
    """The device pins at each drawn port point of one page."""
    found: dict[_XY, dict[Id[Terminal], None]] = defaultdict(dict)
    for symbol in drawing.symbols:
        if names := env.by.get(symbol.id):
            for at, pin in port_points(symbol, env.library):
                if pin in names:
                    found[at][junction_at(model, names[pin])] = None
    return found


def _outline_edges(drawing: Drawing) -> list[Box]:
    """The four sides of each unit frame, as boxes of no width or no height."""
    found: list[Box] = []
    for outline in drawing.outlines:
        xs, ys = [x for x, _ in outline.points], [y for _, y in outline.points]
        x, y, w, h = min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)
        found += [Box(x, y, w, 0), Box(x, y + h, w, 0), Box(x, y, 0, h), Box(x + w, y, 0, h)]
    return found


def _by_place(held: Mapping[_Key, tuple[str, list[_XY]]]) -> tuple[_Key, ...]:
    """The request keys by their first pin, then their last, top-down and left to right."""
    by_last = in_place_order((*max((y, x) for x, y in at), key) for key, (_, at) in held.items())
    return in_place_order((*min((y, x) for x, y in held[key][1]), key) for key in by_last)


def _held(pins: _Pins, part: PagePart, env: _Env) -> dict[_Key, tuple[str, list[_XY]]]:
    """Each wire in each drawn piece it runs in (two of its points there, or its own port's and an open end): text and points."""
    piece = wire_pieces(part.graph.edges)
    held: dict[_Key, tuple[str, list[_XY]]] = {}
    for at in (p for p in piece if p in pins):
        for conductor, text in (one for port in pins[at] for one in env.wires.get(port, {}).items()):
            if text is not None:
                held.setdefault((conductor, piece[at]), (text, []))[1].append(at)
    opens = {piece[at] for at in open_points(part.graph.edges.keys(), pins)}
    alone = {(wire, piece[at]) for at in piece if at in pins and piece[at] in opens for port in pins[at] for wire in env.listed.get(port, {})}
    return {key: found for key, found in held.items() if len(set(found[1])) > 1 or key in alone}


def _offered(
    pins: _Pins, leads: tuple[Mapping[_XY, Lead], list[Lead]], wire: tuple[str, list[_XY]], env: _Env, on: tuple[Id[Conductor], PagePart]
) -> list[Lead]:
    """The leads of the wire's points that carry it, and the runs between dots it goes along, where every wire prints its text."""
    (own, runs), (text, points), (conductor, part) = leads, wire, on
    edges, crossed = part.graph.edges.keys(), (run for run in runs if len({at in run.side for at in points}) > 1)
    return [
        *(
            own[at]
            for at in dict.fromkeys(points)
            if at in own
            and conductor in (there := carried(at, set(own[at].edges), edges, pins, (env.wires, env.listed)))
            and set(there.values()) == {text}
        ),
        *(run for run in crossed if all(t == text for at in run.pins for port in pins.get(at, ()) for t in env.wires.get(port, {}).values())),
    ]


def _marked(model: Model, drawing: Drawing, env: _Env, on: tuple[int, int]) -> tuple[Drawing, list[Id[Conductor]]]:
    """`drawing` with its markings, and the wires of it that got none; `on` is the page's number and text height."""
    index, height = on
    seen = inked(drawing, env.library)
    part, pins = page_part(seen, env.by, env.library), _pins(model, seen, env)
    bodies = [(s.outline, is_marker(s)) for s in seen.symbols if s.outline]
    lanes, stops = [w.lanes for w in seen.wires], part.anchors | {(s.x, s.y) for s in seen.symbols if is_marker(s)}
    leads = pin_leads(part.graph.edges, lanes, stops), dot_runs(part.graph.edges, lanes, stops)
    held, symbol = _held(pins, part, env), library_symbol(env.library, _KEY)
    ink = {key: ink_boxes(symbol, "R0", {_SLOT: text}, env.library, height)[_SLOT] for key, (text, _) in held.items()}
    page = MarkPage(
        tuple(part.graph.edges),
        [*(box for box, marker in bodies if not marker), *_outline_edges(seen)],
        [box for box, marker in bodies if marker],
        drawing.area,
        env.options.mark_gap,
        [t.box for t in page_texts(seen)],
    )
    asked = [(key, Size(ink[key].w, ink[key].h), _offered(pins, leads, held[key], env, (key[0], part))) for key in _by_place(held)]
    placed, unplaced = place_marks(asked, page)
    marks = [_mark((held[key][0], ink[key]), box, index) for key, box in placed.items()]
    return replace(drawing, symbols=(*drawing.symbols, *marks)), [conductor for conductor, _ in unplaced]


def _mark(found: tuple[str, Box], box: Box, index: int) -> DrawnSymbol:
    """The drawn marking whose text ink stands at `box`."""
    text, ink = found
    name = symbol_id("layout", "core", "wire_marking", str(index), str(box.x), str(box.y))
    return DrawnSymbol(id=name, key=_KEY, x=box.x - ink.x, y=box.y - ink.y, orient="R0", slots=((_SLOT, text),), slot_ink=((_SLOT, box),), kind=_KEY)


def _unmarked(model: Model, conductor: Id[Conductor]) -> Finding:
    a, b = natural_sorted(port_designation(model, junction_at(model, end)) for end in conductor_ends(model, conductor))
    message = f"the wire from {a} to {b} is not marked everywhere it is drawn; the wire list states its colour and size"
    return drawn_finding("WIRE_UNMARKED", (conductor,), message)


def mark_wires(
    model: Model, kit: SymbolKit, drawings: Mapping[Id[Page], Drawing], on: tuple[Options, Library]
) -> tuple[dict[Id[Page], Drawing], tuple[Finding, ...]]:
    """Each drawing with its wire markings, and one WIRE_UNMARKED for each wire a page leaves unmarked."""
    options, library = on
    env = _Env(wire_texts(model, node_joins(kit, library)), wire_texts(model), pin_owner(model, kit), options, library)
    pages = layout_of(model, Page)
    marked: dict[Id[Page], Drawing] = {}
    missed: dict[Id[Conductor], None] = {}
    for index, (page, drawing) in enumerate(drawings.items()):
        height = text_room_on(model, sheet_format_of(model, pages[page].sheet_format), library)
        marked[page], left = _marked(model, drawing, env, (index, height))
        missed |= dict.fromkeys(left)
    return marked, tuple(_unmarked(model, conductor) for conductor in missed)
