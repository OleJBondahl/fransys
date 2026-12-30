"""CONNECTION_NOT_DRAWN over the drawn netlist: every conductor end of a drawn port is drawn (R1573, R1617, CP-S2c-1).

The expected side is `derive.far_pins`: each conductor end of a port drawn at its home. An end is drawn when ink joins its two
ports into one piece through no other port, a reference pair or stub names the far port, its line is stubbed, or its where-text is printed.
"""

from dataclasses import replace
from typing import TYPE_CHECKING

from fransys_model.derive import (
    far_pins,
    item_of_port,
    item_unit,
    lowest_common_unit,
    mate_pairs,
    printed_by_release,
    rail_drawn_by,
)
from fransys_model.layout import Page, layout_of

from .drawn_ends import ink_without_conductor
from .drawn_finding import drawn_finding
from .drawn_where import page_printed

if TYPE_CHECKING:
    from collections.abc import Callable, Collection, Iterable, Iterator

    from fransys_model.kernel import Finding, Id, Model
    from fransys_model.vocab import Terminal

    from .drawn_netlist import Netlist

__all__ = ["not_drawn_findings"]


def _roots(net: Netlist, port: str) -> set[object]:
    """The live pieces the port joins by its home point; its copies join where a stub or each placement's where-text ends it (R798, R1396).

    A port of a set that was not drawn has no home to read: its copies on the pages that did draw are all there is (KI-812).
    A piece never runs through a port (`Netlist.opened`, R6480).
    """
    ended = port in net.texted or port in net.skipped
    points = net.placed.get(port, ()) if ended else net.at_home(port)
    return {root for place in points for root in net.opened.get(place, {net.union.find(place)} & net.live)}


def _stubbed(net: Netlist) -> set[tuple[str, str]]:
    """The `(near, far)` conductor ends an off stub or a tag's far lines name, for each marker read back where its text is drawn (R4873)."""
    return {(pair.port.value, pair.far.value) for key, record in net.records.items() if net.markers.get(key) is not None for pair in record.pairs}


def _carried(net: Netlist, end: tuple[str, str], stubbed: Collection[tuple[str, str]] = ()) -> bool:
    """True when the end at `near` is drawn (R1573, R1617, R4873): joined to `far` in one piece by ink, or marked by a stub read back.

    A mark is the stubbed line of `near`. A where-text names a copy, never an end: ink carries it.
    A power symbol's end is one piece with its far symbol by `join_power`, so it needs no term here.
    """
    near, far = end
    if end in net.named or end in stubbed:
        return True
    return bool(_roots(net, near) & _roots(net, far))


def _leaving(model: Model, ends: Iterable[tuple[Id[Terminal], Id[Terminal]]]) -> Iterator[tuple[str, str]]:
    """Each conductor end that leaves a unit printed by its release (R6585): no page of that release draws the conductor."""
    mated = {frozenset((a.value, b.value)) for _, a, b in mate_pairs(model)}
    for near, far in ends:
        units = [item_unit(model, item_of_port(model, port)) for port in (near, far)]
        inner = printed_by_release(model, lowest_common_unit(model, *units))
        if not inner and frozenset((near.value, far.value)) not in mated and any(printed_by_release(model, u) for u in units):
            yield near.value, far.value


def _printed(model: Model, net: Netlist) -> Netlist:
    """`net` read on the pages a document of `model` prints: a mark on any other page is on no paper."""
    pages = frozenset(page for page in layout_of(model, Page) if page_printed(model, page))
    return replace(
        net,
        pages=frozendict({page: part for page, part in net.pages.items() if page in pages}),
        placed=frozendict({port: tuple(at for at in points if at[0] in pages) for port, points in net.placed.items()}),
        records=frozendict({key: record for key, record in net.records.items() if record.page in pages}),
        home=frozendict(dict.fromkeys(net.ids, pages)),
    )


def _reader(net: Netlist, rails: Iterable[tuple[str, str]]) -> Callable[[tuple[str, str]], bool]:
    """Whether `net` draws a `(near, far)` end: `_carried`, or `near` stands the power symbol of the rail terminal `far` in `rails`."""
    symbols = {p for part in net.pages.values() for p in part.powers}
    fed = {end for end in rails if end[0] in symbols}
    stubbed = _stubbed(net)
    return lambda end: end in fed or _carried(net, end, stubbed)


def _unmarked(model: Model, net: Netlist) -> list[tuple[tuple[str, str], bool]]:
    """Each conductor end of a port drawn at its home, or placed on no page, that no wire, reference or where-text draws.

    A pin that stands the power symbol of the flagged rail terminal `far` draws that terminal (`rail_drawn_by`, owner 2026-10-25),
    when its symbol is on a page. An end that leaves a released unit counts on printed pages only (R6585), flagged if unprinted alone.
    """
    held = [net.ids[p] for p in net.ids if p not in net.skipped and (net.at_home(p) or not net.placed.get(p))]
    rails = [(pin.value, terminal.value) for terminal, pins in rail_drawn_by(model).items() for pin in pins]
    pairs = far_pins(model, held)
    leaving = set(_leaving(model, pairs))
    full = _reader(net, rails)
    printed = _reader(_printed(model, net), rails) if leaving else full
    ends = ((n.value, f.value) for n, f in pairs)
    return [(end, end in leaving and full(end)) for end in ends if not (printed if end in leaving else full)(end)]


def _message(net: Netlist, port: str, *, unprinted: bool) -> str:
    """The finding text of an end: a port on no page is named so, with the fix (R4873), as is an end on unprinted pages only (R6978)."""
    if unprinted:
        return "1 conductor end not drawn on a printed page: add a document that prints the place"
    if net.placed.get(port):
        return "1 conductor end not drawn: no wire, reference or where-text"
    return "1 conductor end not drawn: its port is on no drawn page; give its device a place a page draws, or draw its unit"


def not_drawn_findings(model: Model, net: Netlist) -> tuple[Finding, ...]:
    """One finding per conductor end that no wire, reference or where-text draws (R1573, R1617), then per ink run no conductor makes."""
    ends = (
        drawn_finding("CONNECTION_NOT_DRAWN", (net.ids[near],), _message(net, near, unprinted=unprinted))
        for (near, _), unprinted in _unmarked(model, net)
    )
    return (*ends, *ink_without_conductor(model, net))
