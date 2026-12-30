"""REFERENCE_NOT_READABLE: a drawn reference marker or off stub read back against `reference_targets` and `marker_text` (NETS, R2).

The model gives each stored frame cell the candidate markers there. A candidate is drawn when a symbol on its page
carries its port and prints `marker_text` whole, in the frame cell the stored one names. Markers drawn so are joined
by their reference group. An off stub with no reference is drawn when a symbol at its port prints its `marker_text` whole:
the text is the stub's far end, and one text names one set of far ports at one port (the lexicon, S2b). A cell
or text that differs, or one `#n` naming two groups in one drawing set, is an error.
"""

from collections import defaultdict
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from electrical_symbols import MARKER_SLOT
from fransys_layout.symbols import frame_cell
from fransys_model.derive import page_document, reference_targets
from fransys_model.derive.drawing_text import marker_text
from fransys_model.layout import LinkMarker, Page, StarKind, layout_of, sheet_format_of

from .drawn_finding import drawn_finding

if TYPE_CHECKING:
    from collections.abc import Mapping

    from electrical_symbols import Library
    from fransys_model.kernel import Finding, Id, Model, UnionFind

    from .drawn_netlist import Netlist, PagePart

__all__ = ["References", "join_references", "reference_findings"]

XY = tuple[int, int]
type _Fault = tuple[Id[Page], Id[LinkMarker], str]
type _Node = tuple[Id[Page], XY]


@dataclass(frozen=True)
class References:
    """What a reader reads of the markers: faults, each marker's node, each reference's nodes, each stub's listed ports."""

    faults: tuple[_Fault, ...]
    markers: dict[str, _Node]
    groups: dict[object, list[_Node]]
    stubs: dict[_Node, set[str]]
    pairs: list[tuple[_Node, _Node]] = field(default_factory=list)  # the joins made


def _drawn(pages: Mapping[Id[Page], PagePart]) -> dict[tuple[Id[Page], str, str], list[XY]]:
    """The points of the symbols that print a marker text, by page, port value and the whole text."""
    found: dict[tuple[Id[Page], str, str], list[XY]] = defaultdict(list)
    for page, part in pages.items():
        for symbol in part.drawing.symbols:
            if symbol.ports and (text := dict(symbol.slots).get(MARKER_SLOT)) is not None:
                found[page, symbol.ports[0], text].append((symbol.x, symbol.y))
    return found


def _ambiguous(model: Model) -> list[_Fault]:
    """One fault per `#n` that names two groups in one drawing set: the number alone would not tell a reader which."""
    pages, named = layout_of(model, Page), defaultdict(dict)
    for (page, _), ends in reference_targets(model).items():
        for marker, number, group, _ in ends:
            named[pages[page].drawing_set, number].setdefault(group, (page, marker))
    return [
        (page, marker, f"reference number {number} names {len(groups)} groups in one drawing set")
        for (_, number), groups in named.items()
        if len(groups) > 1
        for page, marker in groups.values()
    ]


def _stands(model: Model, page: Id[Page], cell: tuple[int, str], at: list[XY], library: Library) -> bool:
    """True when one of the drawn points lies in the stored frame cell."""
    sheet = sheet_format_of(model, layout_of(model, Page)[page].sheet_format)
    return any(frame_cell(library, sheet, *one) == cell for one in at)


def _lexicon(model: Model, grouped: set[Id[LinkMarker]], pages: Mapping[Id[Page], PagePart]) -> dict[tuple[Id[Page], str, str], list[LinkMarker]]:
    """The stub lexicon: each off stub that is no reference, by the page, port and whole text it prints.

    A reader takes the stub's far ports from the text, so one key must name one set of them.
    """
    found: dict[tuple[Id[Page], str, str], list[LinkMarker]] = defaultdict(list)
    for record in layout_of(model, LinkMarker).values():
        if record.star is StarKind.OFF and record.pairs and record.page in pages and record.id not in grouped:
            found[record.page, record.port.value, marker_text(model, page_document(model, layout_of(model, Page)[record.page]), record)].append(
                record
            )
    return found


def _at_port(part: PagePart, port: str, at: XY, *, mated: bool) -> bool:
    """True when `at` is a node of the page and, for a mated pin, the pin's own mating point."""
    return at in part.nodes and (not mated or part.mating.get(port) == at)


def _held(part: PagePart, port: str, at: list[XY], *, mated: bool) -> tuple[list[XY], str]:
    """The points a stub is read at, and the fault text for when there are none."""
    why = (
        "not drawn at its port" if not at else "on no wire of its net" if not any(one in part.nodes for one in at) else "not at its pin's mating port"
    )
    return [one for one in at if _at_port(part, port, one, mated=mated)], why


def _read_stubs(
    model: Model,
    drawn: Mapping[tuple[Id[Page], str, str], list[XY]],
    pages: Mapping[Id[Page], PagePart],
    grouped: set[Id[LinkMarker]],
    mates: frozenset[tuple[str, str]] = frozenset(),
) -> References:
    """The stubs read back: a stub is read where its whole text is drawn at its port; a mate stub only at its pin's mating point.

    One text naming two far sets at one port, or a text drawn nowhere it is read, is a fault.
    """
    faults: list[_Fault] = []
    read: dict[str, _Node] = {}
    groups: dict[object, list[_Node]] = defaultdict(list)
    listed: dict[_Node, set[str]] = defaultdict(set)
    for (page, port, text), records in _lexicon(model, grouped, pages).items():
        first = records[0]
        held, why = _held(pages[page], port, drawn.get((page, port, text), []), mated=any((port, x.far.value) in mates for x in first.pairs))
        if len({tuple(x.far for x in one.pairs) for one in records}) > 1:
            faults.append((page, first.id, f"reference text {text!r} names different far ports at one port"))
        elif not held:
            faults.append((page, first.id, f"reference prints {text!r}: {why}"))
        else:
            read.update(dict.fromkeys((one.id.value for one in records), (page, held[0])))
            groups[frozenset((port, first.pairs[0].far.value))].append((page, held[0]))
            listed[(page, held[0])].update(x.port.value for one in records for x in one.pairs)
    return References(tuple(faults), read, groups, listed)


def _read_markers(
    model: Model, pages: Mapping[Id[Page], PagePart], drawn: Mapping[tuple[Id[Page], str, str], list[XY]], library: Library
) -> References:
    """Read each reference marker where its text is drawn: the faults, the nodes by group, the node by marker and the ports it lists."""
    markers = layout_of(model, LinkMarker)
    faults, nodes, read, listed = _ambiguous(model), defaultdict(list), {}, defaultdict(set)
    for (page, cell), ends in reference_targets(model).items():
        for marker, number, group, text in (end for end in ends if page in pages):
            at = drawn.get((page, markers[marker].port.value, text), [])
            held = [(page, one) for one in at if one in pages[page].nodes]
            if not _stands(model, page, cell, at, library):
                faults.append((page, marker, f"reference prints {text!r} in cell {cell}: " + ("drawn elsewhere" if at else "not drawn")))
            elif not held:
                faults.append((page, marker, f"reference prints {text!r} on no wire of its net"))
            else:
                nodes[group, number].extend(held)
                read[marker.value] = held[0]
                if markers[marker].pairs:  # an off stub, or a tag naming far pins out of the set
                    listed[held[0]].update(x.port.value for x in markers[marker].pairs)
    return References(tuple(faults), read, nodes, listed)


def join_references(
    model: Model, pages: Mapping[Id[Page], PagePart], library: Library, union: UnionFind[_Node], mates: frozenset[tuple[str, str]] = frozenset()
) -> References:
    """Join the nodes of the markers of each reference group that are read back, and read the stubs; the faults of those that are not."""
    drawn = _drawn(pages)
    marked = _read_markers(model, pages, drawn, library)
    stubs = _read_stubs(model, drawn, pages, {m for ends in reference_targets(model).values() for m, *_ in ends}, mates)
    pairs = [(joined[0], node) for joined in marked.groups.values() for node in joined[1:]]
    for first, second in pairs:
        union.union(first, second)
    return References(
        (*marked.faults, *stubs.faults),
        {**marked.markers, **stubs.markers},
        {**marked.groups, **stubs.groups},
        {**marked.stubs, **stubs.stubs},
        pairs,
    )


def _on_other_net(net: Netlist) -> list[_Fault]:
    """Each off stub, in the completed union, whose node is not in the ink piece of its port: a stub read on another net's wire."""
    faults: list[_Fault] = []
    for key, record in net.records.items():
        if not record.pairs or (node := net.markers.get(key)) is None:
            continue
        port, root = record.port.value, net.union.find(node)
        if (own := {net.union.find(at) for at in net.placed.get(port, ()) if at[0] == node[0]}) and root not in own:
            there = next((net.nets[p] for p, ats in net.placed.items() for at in ats if net.union.find(at) == root), "no port")
            msg = f"reference of {port} naming {record.pairs[0].far.value} is on a wire of net {there}, not of the port's net {net.nets.get(port)}"
            faults.append((node[0], record.id, f"{msg}; draw it on the wire of {port}"))
    return faults


def reference_findings(net: Netlist) -> tuple[Finding, ...]:
    """REFERENCE_NOT_READABLE per fault of the netlist's reference reading, and per off stub read on another net's wire."""
    faults = (*net.unreadable, *_on_other_net(net))
    return tuple(drawn_finding("REFERENCE_NOT_READABLE", (page, marker), message) for page, marker, message in faults)
