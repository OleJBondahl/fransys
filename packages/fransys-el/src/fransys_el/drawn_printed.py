"""PRINTED_TEXT_WRONG: each text a finished `Drawing` prints, read back against the derive function the writer calls (NETS).

Six readers, each `(model, net) -> Iterator[(subjects, message)]`: pin markings, tags, where-texts, frame titles, power potentials,
wire markings; a seventh reads the placed cable blocks, `(model, block)`: cable headings and core texts (T9).
The expected side is derive's; the drawn side is the `Drawing`, so a text changed after the write is a finding (CORRECTNESS-PROOF, ruling 9).
"""

from collections import Counter, defaultdict
from itertools import chain
from typing import TYPE_CHECKING

from electrical_symbols import is_generic_box, marking_slot
from fransys_layout.symbols import library_symbol
from fransys_model.derive import (
    box_pin_text,
    build_indexes,
    conductor_ends,
    conductor_role,
    hidden_pins,
    junction_at,
    port_marking,
    port_power_text,
    printed_strip_tag,
    printed_tag,
    symbol_placements,
    wire_marking,
)
from fransys_model.derive.cable_drawing import block_cables, cable_heading, core_texts

from .block_findings import block_reading
from .drawn_finding import drawn_finding
from .drawn_power import POWER_KEYS, page_unit
from .drawn_where import first_places, symbol_ports
from .kit_keys import function_of
from .placement_views import MARKER_KEYS

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Mapping
    from collections.abc import Set as AbstractSet
    from typing import Any

    from electrical_symbols import Library
    from fransys_layout import CableLayout, PlacedBlock
    from fransys_layout.core import Box
    from fransys_layout.drawing import Drawing
    from fransys_model.kernel import Finding, Id, Model
    from fransys_model.layout import Page
    from fransys_model.vocab import Conductor, Terminal

    from .drawn_netlist import Netlist, PagePart

__all__ = ["cable_text_findings", "carried", "declared_marks", "marks_read", "open_points", "printed_findings", "wire_texts"]

_BEND = 2  # a plain bend has two edges; a dot has more

type _Row = tuple[tuple[Id[Any], ...], str]
type _XY = tuple[int, int]
type _Wires = Mapping[Id[Terminal], Mapping[Id[Conductor], str | None]]
type _Sides = tuple[tuple[Id[Terminal], ...], ...]
type _Points = Mapping[_XY, Iterable[Id[Terminal]]]


def declared_marks(drawings: Mapping[Id[Page], Drawing], by: Mapping[str, Mapping[str, Id[Terminal]]], library: Library) -> dict[str, str]:
    """Each port to the marking slot id its symbol declares at that pin; a generic box marks every port (R4657)."""
    found = {}
    for drawing in drawings.values():
        for symbol in drawing.symbols:
            if symbol.id not in by:
                continue
            declared = None if is_generic_box(symbol.key) else {slot.id for slot in library_symbol(library, symbol.key, symbol.poles).slots}
            found.update({port.value: marking_slot(pin) for pin, port in by[symbol.id].items() if declared is None or marking_slot(pin) in declared})
    return found


def _markings(model: Model, net: Netlist) -> Iterator[_Row]:
    """A declared marking slot whose drawn text is not `port_marking` of its port (hidden pins skipped)."""
    hidden = hidden_pins(model)
    symbols = [symbol for part in net.pages.values() for symbol in part.drawing.symbols]
    drawn = {(symbol.id, slot): text for symbol in symbols for slot, text in symbol.slots}
    boxes = {symbol.id for symbol in symbols if is_generic_box(symbol.key)}
    for port, slot in net.marks.items():
        if net.ids[port] in hidden:
            continue
        text = box_pin_text if net.owners[port] in boxes else port_marking
        want, got = text(model, net.ids[port]) or "", drawn.get((net.owners[port], slot), "")
        if want != got:
            yield (net.ids[port],), f"symbol {net.owners[port]} prints {got!r} in slot {slot} where the port is marked {want!r}"


def _tags(model: Model, net: Netlist) -> Iterator[_Row]:
    """A TAG text of a drawn symbol or strip run that is not its printed tag, and a tag owed and not drawn (G11-NAMES)."""
    for page, part in net.pages.items():
        unit = page_unit(model, page)
        keyed = [(s, net.keys[s.id]) for s in part.drawing.symbols if s.id in net.keys]
        owed = {s.id: (k, printed_tag(model, k, unit=unit, alone=(page, s.id) in net.alone, boxed=is_generic_box(s.key))) for s, k in keyed}
        leads = [(strip, net.keys[lead]) for at, strip, lead in net.strips if at == page]
        owed |= {strip: (key, printed_strip_tag(model, key, unit=unit)) for strip, key in leads}
        runs, drawn = Counter(strip for strip, _ in leads), Counter[str]()
        for text in part.drawing.texts:
            if getattr(text, "kind", "") != "TAG" or text.owner not in owed:  # DrawnText.kind, read as in drawing_invariants
                continue
            drawn[text.owner] += 1
            key, want = owed[text.owner]
            if text.text != want:
                yield (key, page), f"a tag reads {text.text!r} where the model gives {want!r}"
        for owner, (key, want) in owed.items():
            if drawn[owner] < runs.get(owner, 1):
                yield (key, page), f"the tag {want!r} is not printed"


def _where(model: Model, net: Netlist) -> Iterator[_Row]:
    """A WHERE line under a placed tag that is no `tag_places` line, and a `tag_places` line not printed (R2993, R6614, R7325)."""
    for page, part in net.pages.items():
        for owner, texts in _under_tags(net, part).items():
            function = function_of(model, net.keys[owner])
            ports = symbol_ports(net, owner)
            here = next((r for r in symbol_placements(model, function, ports) if r[0] == page), None)
            wanted = dict(first_places(model, function, here, ports)) if here else {}
            for line in (text for kind, text in texts if kind == "WHERE" and text not in wanted):
                yield (
                    (function,),
                    f"symbol {owner} prints the where-text {line!r} where the model gives {len(wanted)} other placements, none printing it",
                )
            printed = {text for _, text in texts}
            for line in (line for line in wanted if line not in printed and any(kind == "TAG" for kind, _ in texts)):
                yield (function,), f"symbol {owner} does not print the where-text {line!r} the model gives"


def _under_tags(net: Netlist, part: PagePart) -> Mapping[str, list[tuple[str, str]]]:
    """The TAG and WHERE texts of each placed symbol of the page `part`, as `(kind, text)`."""
    found: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for text in part.drawing.texts:
        if (kind := getattr(text, "kind", "")) in {"TAG", "WHERE"} and net.keys.get(text.owner or "") is not None:
            found[text.owner or ""].append((kind, text.text))
    return found


def _outlines(_model: Model, net: Netlist) -> Iterator[_Row]:
    """A frame label that is not the title of its unit (`frame_titles`)."""
    for page, part in net.pages.items():
        for outline in (o for o in part.drawing.outlines if o.id in net.titles):
            got = outline.label.text if outline.label else ""
            if got != net.titles[outline.id]:
                yield (page,), f"frame {outline.id} prints {got!r} where its unit's title is {net.titles[outline.id]!r}"


def _powers(model: Model, net: Netlist) -> Iterator[_Row]:
    """A power symbol whose printed potential is not `port_power_text` of its port (A5)."""
    for part in net.pages.values():
        for symbol in (s for s in part.drawing.symbols if s.key in POWER_KEYS and s.ports):
            port = net.ids[symbol.ports[0]]
            want = port_power_text(model, port)
            for slot, text in symbol.slots if want is not None else ():
                if text != want:
                    yield (port,), f"symbol {symbol.id} prints {text!r} in slot {slot} where the net's potential is {want!r}"


def wire_texts(model: Model, nodes: Iterable[tuple[Id[Terminal], Id[Terminal]]] = ()) -> _Wires:
    """Each pin's wires and cable cores with their marking texts, a core's `None`; a junction's port reads as its pin.

    A junction's own stub to its pin joins a port to itself and is no wire of that pin. Two ports of `nodes` hold each other's.
    """
    found: dict[Id[Terminal], dict[Id[Conductor], str | None]] = defaultdict(dict)
    for port, held in build_indexes(model).conductors_by_port.items():
        for conductor in (c for c in held if conductor_role(model, c).carries):
            a, b = (junction_at(model, end) for end in conductor_ends(model, conductor))
            if a != b:
                found[junction_at(model, port)][conductor] = wire_marking(model, conductor, "all")
    for a, b in nodes:
        found[a] |= found[b]
        found[b] = found[a]
    return found


def open_points(edges: AbstractSet[frozenset[_XY]], pins: _Points) -> set[_XY]:
    """The wire ends at no pin: at a marker or a power symbol, past which the wire goes on."""
    return {at for at, met in Counter(chain(*edges)).items() if met == 1 and at not in pins}


def carried(
    pin: _XY, run: AbstractSet[frozenset[_XY]], edges: AbstractSet[frozenset[_XY]], pins: _Points, wires: tuple[_Wires, _Wires]
) -> dict[Id[Conductor], str | None]:
    """The wires and cores at `pin` along its lead `run`: far pin beyond it, or a loop; past an open end, those its port lists.

    `wires` holds each node's wires and each port's own.
    """
    beyond = _beyond(next(at for at, met in Counter(chain(*run)).items() if met == 1 and at != pin), edges - run)
    far = stated(wires[0], (tuple(port for at in beyond for port in pins.get(at, ())),))[0]
    far |= stated(wires[1], (tuple(pins[pin]),))[0] if beyond & open_points(edges, pins) else {}
    return {c: text for c, text in stated(wires[0], (tuple(pins[pin]),))[0].items() if pin in beyond or c in far}


def _apart(box: Box, edge: frozenset[_XY]) -> int:
    """The gap between a box and a wire edge: the greater of the gaps on the two axes."""
    (x0, y0), (x1, y1) = min(edge), max(edge)
    return max(x0 - box.x - box.w, box.x - x1, y0 - box.y - box.h, box.y - y1, 0)


def _run(edge: frozenset[_XY], near: Mapping[_XY, list[_XY]], stops: frozenset[_XY]) -> tuple[frozenset[frozenset[_XY]], tuple[_XY, ...]]:
    """The edges of the run of wire through `edge`, and its two ends: each a stop or a branch."""
    run, ends = {edge}, list[_XY]()
    a, b = edge
    for start, to in ((a, b), (b, a)):
        last, at = start, to
        while at not in stops and len(near[at]) == _BEND:
            last, at = at, next(p for p in near[at] if p != last)
            run.add(frozenset((last, at)))
        ends.append(at)
    return frozenset(run), tuple(ends)


def _beyond(start: _XY, edges: AbstractSet[frozenset[_XY]]) -> set[_XY]:
    """The points that `edges` wire to `start`."""
    seen, rest = {start}, set(edges)
    while more := {edge for edge in rest if edge & seen}:
        seen.update(*more)
        rest -= more
    return seen


def stated(wires: _Wires, sides: _Sides) -> tuple[dict[Id[Conductor], str | None], list[Id[Conductor]]]:
    """Every wire at a marking's pins, and those it states: the wires with a pin in each of its sides."""
    held = [{c: text for port in side for c, text in wires.get(port, {}).items()} for side in sides]
    every: dict[Id[Conductor], str | None] = {c: text for one in held for c, text in one.items()}
    return every, [c for c in every if all(c in one for one in held)]


def marks_read(net: Netlist) -> Iterator[tuple[Id[Page], str, Box, _Sides, tuple[AbstractSet[frozenset[_XY]], Iterable[_XY], _Points]]]:
    """Each drawn wire marking: its page, text, box, the pins of the run of wire nearest it, that run, its ends and the page's pins.

    One side for a pin's lead: its pins. Two for a run between dots: the pins past each end. An empty side
    when two runs are as near, or the nearest ends at no pin with one drawn direction.
    """
    for page, part in net.pages.items():
        near: dict[_XY, list[_XY]] = defaultdict(list)
        for a, b in part.graph.edges:
            near[a].append(b)
            near[b].append(a)
        stops = part.anchors | {(s.x, s.y) for s in part.drawing.symbols if s.key in MARKER_KEYS}
        pins: dict[_XY, list[Id[Terminal]]] = defaultdict(list)
        for port, at in (*part.ports.items(), *part.mating.items()):
            pins[at].append(net.ids[port])
        for symbol in (s for s in part.drawing.symbols if s.key == "wire-marking"):
            (((_, text),), ((_, box),)) = symbol.slots, symbol.slot_ink
            apart = {edge: _apart(box, edge) for edge in part.graph.edges}
            runs = dict(_run(edge, near, stops) for edge, gap in apart.items() if gap == min(apart.values()))
            run, ends = next(iter(runs.items())) if len(runs) == 1 else (frozenset[frozenset[_XY]](), ())
            points = [[at for at in ends if len(near[at]) == 1]]
            if ends and all(len(near[at]) > _BEND for at in ends) and ends[1] not in (first := _beyond(ends[0], part.graph.edges.keys() - run)):
                points = [first, _beyond(ends[1], part.graph.edges.keys() - run)]
            yield page, text, box, tuple(tuple(port for at in side for port in pins.get(at, ())) for side in points), (run, points[0], pins)


def _wire_marks(model: Model, net: Netlist) -> Iterator[_Row]:
    """A wire marking that states no wire of the run it stands on, or is not the marking of every wire it speaks for."""
    wires = wire_texts(model, (j for j in net.joins if len({net.owners.get(p.value) for p in j}) == 1)), wire_texts(model)  # no bridge
    for page, text, box, sides, (run, ends, pins) in marks_read(net):
        every, along = stated(wires[0], sides)
        if len(sides) == 1:
            every = along = carried(next(at for at in ends if at in pins), run, net.pages[page].graph.edges.keys(), pins, wires) if sides[0] else {}
        if not along or any(want != text for want in every.values()):
            yield (*every,) or (page,), f"the wire marking {text!r} at {box.x}, {box.y} is not that of every wire on a run beside it"


def printed_findings(model: Model, net: Netlist) -> tuple[Finding, ...]:
    """PRINTED_TEXT_WRONG per drawn text that is not its derive text."""
    readers = (_markings, _tags, _where, _outlines, _powers, _wire_marks)
    return tuple(drawn_finding("PRINTED_TEXT_WRONG", subjects, message) for read in readers for subjects, message in read(model, net))


def _cable_rows(model: Model, block: PlacedBlock) -> Iterator[_Row]:
    """A cable heading or core text a block prints that is not `cable_heading` or `core_texts` of the model."""
    cables = {cable.cable: cable for cable in block_cables(model, *block_reading(block))}
    for box in block.boxes:
        want = cable_heading(model, cables[box.cable]) if box.cable in cables else None
        if want is not None and box.heading != want:
            yield (box.cable,), f"block {block.subject} prints the cable heading {box.heading!r} where the model gives {want!r}"
    texts = core_texts(model, *block_reading(block))
    for wire in (w for w in block.wires if w.conductor in texts and w.text != texts[w.conductor]):
        yield (wire.conductor,), f"block {block.subject} prints the core text {wire.text!r} where the model gives {texts[wire.conductor]!r}"


def cable_text_findings(model: Model, layout: CableLayout) -> tuple[Finding, ...]:
    """PRINTED_TEXT_WRONG per cable heading or core text of a placed block that is not its derive text (T9)."""
    return tuple(
        drawn_finding("PRINTED_TEXT_WRONG", subjects, message) for block in layout.blocks.values() for subjects, message in _cable_rows(model, block)
    )
