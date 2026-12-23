"""PRINTED_TEXT_WRONG: each text a finished `Drawing` prints, read back against the derive function the writer calls (G01-CONNECTED).

Five readers, each `(model, net) -> Iterator[(subjects, message)]`: pin markings, tags, where-texts, frame titles, power potentials;
a sixth reads the placed cable blocks, `(model, block)`: cable headings and core texts (T9).
The expected side is derive's; the drawn side is the `Drawing`, so a text changed after the write is a finding (CORRECTNESS-PROOF, ruling 9).
"""

from typing import TYPE_CHECKING

from electrical_symbols import is_generic_box, marking_slot
from fransys_layout.symbols import library_symbol
from fransys_model.derive import (
    box_pin_text,
    function_placements,
    hidden_pins,
    port_marking,
    port_power_text,
    printed_tag,
)
from fransys_model.derive.cable_drawing import block_cables, cable_heading, core_texts

from .block_findings import block_reading
from .drawn_finding import drawn_finding
from .drawn_power import POWER_KEYS, page_unit
from .drawn_where import where_places, where_text
from .kit_keys import function_of

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping
    from typing import Any

    from electrical_symbols import Library
    from fransys_layout import CableLayout, PlacedBlock
    from fransys_layout.drawing import Drawing
    from fransys_model.kernel import Finding, Id, Model
    from fransys_model.layout import Page
    from fransys_model.vocab import Terminal

    from .drawn_netlist import Netlist

__all__ = ["cable_text_findings", "declared_marks", "printed_findings"]

type _Row = tuple[tuple[Id[Any], ...], str]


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
    """A TAG text of a drawn symbol that is not `printed_tag` (a strip tag has no owner yet, N3)."""
    for page, part in net.pages.items():
        unit = page_unit(model, page)
        boxes = {s.id for s in part.drawing.symbols if is_generic_box(s.key)}
        for text in part.drawing.texts:
            key = net.keys.get(text.owner or "")
            if getattr(text, "kind", "") != "TAG" or key is None:  # DrawnText.kind, read as in drawing_invariants
                continue
            want = printed_tag(model, key, unit=unit, alone=(page, text.owner) in net.alone, boxed=text.owner in boxes)
            if text.text != want:
                yield (key,), f"symbol {text.owner} prints the tag {text.text!r} where the model gives {want!r}"


def _where(model: Model, net: Netlist) -> Iterator[_Row]:
    """A WHERE line of a placed terminal that is not `where_text` of one of its other placements or the stand places it names (R2993)."""
    rows = function_placements(model)
    for page, part in net.pages.items():
        for text in (t for t in part.drawing.texts if getattr(t, "kind", "") == "WHERE" and net.keys.get(t.owner or "") is not None):
            function = function_of(model, net.keys[text.owner or ""])
            here = next((r for r in rows.get(function, ()) if r[0] == page), None)
            wanted = {where_text(model, here, there) for there in where_places(model, function, page)} if here else set()
            if text.text not in wanted:
                yield (
                    (function,),
                    f"symbol {text.owner} prints the where-text {text.text!r} where the model gives {len(wanted)} other placements, none printing it",
                )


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


def printed_findings(model: Model, net: Netlist) -> tuple[Finding, ...]:
    """PRINTED_TEXT_WRONG per drawn text that is not its derive text."""
    readers = (_markings, _tags, _where, _outlines, _powers)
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
