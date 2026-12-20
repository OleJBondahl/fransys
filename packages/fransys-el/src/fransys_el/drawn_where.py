"""The ports whose placements each draw a where-text naming the other (R1396, R1397).

A terminal placed more than once prints under each tag where every other placement is, one line each. That text is a drawn join, like a
reference pair: it is compared by recomputing `position_at` for the other placement's page and cell, never by
reading the printed string.
"""

from typing import TYPE_CHECKING

from fransys_model.derive import (
    cell_destination,
    drawn_stands,
    far_pins,
    function_placements,
    function_role,
    port_function,
    position_at,
    where_targets,
)
from fransys_model.derive.page_nav import same_pdf, stand_places
from fransys_model.layout import FrameCell, Page, layout_of

from .drawn_finding import drawn_finding

if TYPE_CHECKING:
    from fransys_model.kernel import Finding, Id, Model
    from fransys_model.vocab import Function

    from .drawn_netlist import Netlist

__all__ = ["terminal_off_page", "where_joined", "where_link", "where_named", "where_places", "where_text"]

type _Place = tuple[Id[Page], FrameCell]


def where_text(model: Model, here: _Place, there: _Place) -> str:
    """The where-text of the placement `here`: where `there` is, read from `here`'s page (R1397)."""
    pages = layout_of(model, Page)
    return position_at(model, pages[here[0]], pages[there[0]], there[1].column, there[1].row)


def where_places(model: Model, function: Id[Function], page: Id[Page]) -> tuple[_Place, ...]:
    """The places a terminal's tag on `page` names under it: each placement of a `where_targets` function off `page`, once (R1397, R5652)."""
    rows = function_placements(model)
    return tuple(dict.fromkeys(at for f, _ in where_targets(model, function) for at in rows.get(f, ()) if at[0] != page))


def where_link(model: Model, here: _Place, there: _Place) -> str | None:
    """The destination label of the cell of `there`, or `None` when `there` is outside the PDF that prints `here` (PDF-LINKS R1, R3)."""
    pages = layout_of(model, Page)
    if not same_pdf(model, pages[here[0]], pages[there[0]], None):
        return None
    return cell_destination(model, pages[there[0]], there[1])


def where_joined(model: Model, net: Netlist) -> set[str]:
    """The ports of two placements that each own a text equal to `where_text` of the other placement."""
    rows = function_placements(model)
    found = set()
    for port, owner in net.owners.items():
        function = port_function(model, net.ids[port])
        both = rows.get(function, []) if function is not None else []
        if len(both) > 1 and all(_names(model, net, owner, here, there) for here in both for there in both if there[0] != here[0]):
            found.add(port)
    return found


def where_named(model: Model, net: Netlist) -> set[tuple[str, str]]:
    """The `(port, far)` ends of a rail terminal's replica whose every far stand's position is printed under its tag (R2993)."""
    found = set()
    for port, owner in net.owners.items():
        function = port_function(model, net.ids[port])
        stands = () if function is None else stand_places(model, function)
        if stands and all(_names(model, net, owner, here, there) for here in function_placements(model).get(function, ()) for _, there in stands):
            found.update((port, far.value) for far, _ in stands)
    return found


def _names(model: Model, net: Netlist, owner: str, here: _Place, there: _Place) -> bool:
    """True when the symbol `owner` draws, on the page of `here`, the position of `there`."""
    part = net.pages.get(here[0])
    wanted = where_text(model, here, there)
    return part is not None and any(t.owner == owner and t.text == wanted for t in part.drawing.texts)


def _terminal(model: Model, port: str, net: Netlist) -> bool:
    """True when `port` is a terminal's."""
    function = port_function(model, net.ids[port])
    return function is not None and function_role(model, function).terminal


def terminal_off_page(model: Model, net: Netlist) -> tuple[Finding, ...]:
    """One finding per terminal conductor end whose far end is drawn on a page of the terminal's scope with no point of it (KI-647)."""
    held = [net.ids[p] for p in net.placed if net.at_home(p) and p not in net.skipped and _terminal(model, p, net)]
    railed = drawn_stands(model)
    found = []
    for near, far in far_pins(model, held):
        here = {page for page, _ in net.placed.get(near.value, ())}
        pages = [page for page, _ in net.placed.get(far.value, ())]
        if near in railed or far in railed or (_terminal(model, far.value, net) and here & set(pages)):
            continue
        found.extend(
            drawn_finding(
                "TERMINAL_BLOCK_OFF_PAGE", (near,), f"terminal conductor end drawn off the terminal's page: {far.value} on page {page.value}"
            )
            for page in pages
            if page in net.home[near.value] and page not in here
        )
    return tuple(found)
