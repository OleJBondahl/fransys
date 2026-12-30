"""The ports whose placements each draw a where-text naming the other (R1396, R1397).

A terminal placed more than once prints under each tag where every other placement is, one line each, and a contact off its coil's page
prints the coil's place (R6614). That text is a drawn join, like a
reference pair: it is compared by recomputing `position_at` for the other placement's page and cell, never by
reading the printed string.
"""

from collections import defaultdict
from typing import TYPE_CHECKING

from fransys_model.derive import (
    cell_destination,
    function_placements,
    named_across,
    page_document,
    port_function,
    position_at,
    printed_by_release,
    printing_document,
    prints_where,
    set_context,
    set_unit,
    stub_far,
    stub_texts,
    symbol_placements,
    where_line,
    where_targets,
)
from fransys_model.derive.page_nav import coil_places, interlock_places, same_pdf, stand_places
from fransys_model.layout import DrawingSet, FrameCell, Page, layout_of

if TYPE_CHECKING:
    from fransys_model.kernel import Id, Model
    from fransys_model.vocab import Document, Function, Terminal

    from .drawn_netlist import Netlist

__all__ = [
    "first_places",
    "page_printed",
    "tag_places",
    "where_joined",
    "where_link",
    "where_named",
    "where_places",
    "where_text",
]

type _Place = tuple[Id[Page], FrameCell]


def where_text(model: Model, document: Id[Document] | None, here: _Place, there: _Place) -> str:
    """The where-text of the placement `here`: where `there` is, read from `here`'s page (R1397)."""
    pages = layout_of(model, Page)
    return position_at(model, document, pages[here[0]], pages[there[0]], there[1])


def where_places(model: Model, function: Id[Function], page: Id[Page], ports: tuple[Id[Terminal], ...]) -> tuple[_Place, ...]:
    """The places a terminal's tag on `page` names under it: each placement of a `where_targets` function off `page`, once (R1397, R5652)."""
    rows = function_placements(model)
    own = symbol_placements(model, function, ports)
    found = (at for f, _ in where_targets(model, function) for at in (own if f == function else rows.get(f, ())) if at[0] != page)
    return tuple(dict.fromkeys(at for at in found if _on_paper(model, at[0])))


def page_printed(model: Model, page: Id[Page]) -> bool:
    """True when a document prints the set of `page`: where-texts and CONNECTION_NOT_DRAWN both ask here (R6978)."""
    drawn = layout_of(model, DrawingSet)[layout_of(model, Page)[page].drawing_set]
    return printing_document(model, set_unit(drawn), drawn.location) is not None


def _on_paper(model: Model, page: Id[Page]) -> bool:
    """False for a page of a released unit that no document prints: a where-text never names it (R6585)."""
    drawn = layout_of(model, DrawingSet)[layout_of(model, Page)[page].drawing_set]
    return page_printed(model, page) or not printed_by_release(model, set_unit(drawn))


def first_places(model: Model, function: Id[Function], here: _Place, ports: tuple[Id[Terminal], ...]) -> tuple[tuple[str, _Place | None], ...]:
    """The `tag_places` of the page's first document: what layout measures and the checks read."""
    return tag_places(model, page_document(model, layout_of(model, Page)[here[0]]), function, here, ports)


def tag_places(
    model: Model, document: Id[Document] | None, function: Id[Function], here: _Place, ports: tuple[Id[Terminal], ...]
) -> tuple[tuple[str, _Place | None], ...]:
    """Each line under the tag of `function` at `here` with the place it names: the `where_places`, a contact's coil, an interlocked coil.

    Placement, printing and the printed-text check all read this one answer (R6614); a place line names its cable (R6631).
    Across PDFs a copy prints its cable name alone (R7086), any other stand the stub's text (R7079).
    """
    places = where_places(model, function, here[0], ports) if prints_where(model, ports) else ()
    own, pages = symbol_placements(model, function, ports), layout_of(model, Page)
    found = []
    for there in places:
        if named_across(document, page_document(model, pages[there[0]], document)):
            lines = (where_line(model, here[0], ports, where_text(model, document, here, there)),)
        elif there in own:
            lines = (where_line(model, here[0], ports, ""),)
        else:
            lines = _stub_lines(model, function, here[0], ports, there)
        found.extend((line, there) for line in lines if line)
    coils = coil_places(model, document, function, here[0])
    named = ((where_text(model, document, here, at), at) for at in coils if named_across(document, page_document(model, pages[at[0]], document)))
    return (*found, *named, *interlock_places(model, document, function, here[0]))


def _stub_lines(model: Model, function: Id[Function], page: Id[Page], ports: tuple[Id[Terminal], ...], there: _Place) -> tuple[str, ...]:
    """The stub text of each stand of `function` drawn at `there`, as a stub on `page` prints it."""
    drawn = layout_of(model, DrawingSet)[layout_of(model, Page)[page].drawing_set]
    pins = [pin for pin, at in stand_places(model, function) if at == there]
    return stub_texts(model, set_context(drawn), stub_far(model, ports, pins), north=False)


def where_link(model: Model, document: Id[Document] | None, here: _Place, there: _Place | None) -> str | None:
    """The destination label of the cell of `there`; `None` with no place or one outside the PDF of `document` (PDF-LINKS R1, R3)."""
    pages = layout_of(model, Page)
    if there is None or not same_pdf(model, pages[here[0]], pages[there[0]], document):
        return None
    return cell_destination(model, document, pages[there[0]], there[1])


def where_joined(model: Model, net: Netlist) -> set[str]:
    """The ports of two placements that each print their tag and the `tag_places` lines naming the others (R7079)."""
    found = set()
    held = defaultdict(list)
    for port, owner in net.owners.items():
        held[owner].append(net.ids[port])
    for port, owner in net.owners.items():
        function = port_function(model, net.ids[port])
        if function is None:
            continue
        ports = tuple(held[owner])
        both = symbol_placements(model, function, ports)
        if len(both) > 1 and all(
            _tagged(net, owner, here[0])
            and all(_prints(net, owner, here[0], line) for line, there in first_places(model, function, here, ports) if there in both)
            for here in both
        ):
            found.add(port)
    return found


def _tagged(net: Netlist, owner: str, page: Id[Page]) -> bool:
    """True when `page` draws the tag of the symbol `owner`."""
    part = net.pages.get(page)
    return part is not None and any(t.owner == owner and getattr(t, "kind", "") == "TAG" for t in part.drawing.texts)


def _prints(net: Netlist, owner: str, page: Id[Page], line: str) -> bool:
    part = net.pages.get(page)
    return part is not None and any(t.owner == owner and t.text == line for t in part.drawing.texts)


def symbol_ports(net: Netlist, owner: str) -> tuple[Id[Terminal], ...]:
    """The ports the symbol `owner` draws."""
    return tuple(net.ids[p] for p, sym in net.owners.items() if sym == owner)


def where_named(model: Model, net: Netlist) -> set[tuple[str, str]]:
    """The `(port, far)` ends of a rail terminal's replica whose every far stand's position is printed under its tag (R2993)."""
    found = set()
    for port, owner in net.owners.items():
        function = port_function(model, net.ids[port])
        stands = () if function is None else stand_places(model, function)
        if (
            function is not None
            and stands
            and all(
                _names(model, net, (owner, function), here, there) for here in function_placements(model).get(function, ()) for _, there in stands
            )
        ):
            found.update((port, far.value) for far, _ in stands)
    return found


def _names(model: Model, net: Netlist, drawn: tuple[str, Id[Function]], here: _Place, there: _Place) -> bool:
    """True when the symbol `owner` of `drawn` draws, on the page of `here`, the `tag_places` lines of `there`."""
    owner, function = drawn
    lines = [line for line, at in first_places(model, function, here, symbol_ports(net, owner)) if at == there]
    return bool(lines) and all(_prints(net, owner, here[0], line) for line in lines)
