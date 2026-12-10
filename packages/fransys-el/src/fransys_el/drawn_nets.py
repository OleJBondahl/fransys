"""CONNECTION_NOT_DRAWN over the drawn netlist: every conductor end of a drawn port is drawn (R1573, R1617, CP-S2c-1).

The expected side is `derive.far_pins`: each conductor end of a port drawn at its home. An end is drawn when ink joins its two
ports into one piece, a reference pair or stub names the far port, its line is stubbed, or its where-text is printed.
"""

from typing import TYPE_CHECKING

from fransys_model.derive import far_pins, rail_drawn_by
from fransys_model.layout import StarKind

from .drawn_ends import ink_without_conductor
from .drawn_finding import drawn_finding

if TYPE_CHECKING:
    from collections.abc import Collection

    from fransys_model.kernel import Finding, Id, Model
    from fransys_model.layout import Page

    from .drawn_netlist import Netlist

__all__ = ["not_drawn_findings"]

type _Node = tuple[Id[Page], tuple[int, int]]


def _lined(net: Netlist, port: str) -> bool:
    """True when the port's home page stubs the port's line, the end of every conductor of that line, and the port stands on a node (R481)."""
    stubbed = any((page, net.lined.get(port, "")) in net.stub_lines for page in net.home.get(port, ()))
    return stubbed and any(at in net.pages[page].nodes for page, at in net.at_home(port))


def _roots(net: Netlist, port: str) -> set[_Node]:
    """The live components the port joins by its home point; its copies join where a stub or each placement's where-text ends it (R798, R1396).

    A port of a set that was not drawn has no home to read: its copies on the pages that did draw are all there is (KI-812).
    """
    ended = _lined(net, port) or port in net.texted or port in net.skipped
    points = net.placed.get(port, ()) if ended else net.at_home(port)
    return {net.union.find(place) for place in points} & net.live


def _stubbed(net: Netlist) -> set[tuple[str, str]]:
    """The `(near, far)` conductor ends an off stub names, for each stub read back where its text is drawn (R4873)."""
    return {
        (pair.port.value, pair.far.value)
        for key, record in net.records.items()
        if record.star is StarKind.OFF and net.markers.get(key) is not None
        for pair in record.pairs
    }


def _carried(net: Netlist, end: tuple[str, str], stubbed: Collection[tuple[str, str]] = ()) -> bool:
    """True when the end at `near` is drawn (R1573, R1617, R4873): joined to `far` in one piece by ink, or marked by a stub read back.

    A mark is the stubbed line of `near`. A where-text names a copy, never an end: ink carries it.
    A power symbol's end is one piece with its far symbol by `join_power`, so it needs no term here.
    """
    near, far = end
    if _lined(net, near) or end in net.named or end in stubbed:
        return True
    return bool({net.union.find(r) for r in _roots(net, near)} & {net.union.find(r) for r in _roots(net, far)})


def _unmarked(model: Model, net: Netlist) -> list[tuple[str, str]]:
    """Each `(near, far)` conductor end of a port drawn at its home, or placed on no page, that no wire, reference, stub or where-text draws.

    A pin that stands the power symbol of the flagged rail terminal `far` draws that terminal (`rail_drawn_by`, owner 2026-10-25),
    when its symbol is on a page: a rail-fed pin with no symbol drawn is a conductor end no ink draws.
    """
    held = [net.ids[p] for p in net.ids if p not in net.skipped and (net.at_home(p) or not net.placed.get(p))]
    symbols = {p for part in net.pages.values() for p in part.powers}
    fed = {(pin.value, terminal.value) for terminal, pins in rail_drawn_by(model).items() for pin in pins if pin.value in symbols}
    ends = ((n.value, f.value) for n, f in far_pins(model, held))
    stubbed = _stubbed(net)
    return [end for end in ends if end not in fed and not _carried(net, end, stubbed)]


def _message(net: Netlist, port: str) -> str:
    """The finding text of an end: a port on no page is named so, with the fix (R4873)."""
    if net.placed.get(port):
        return "1 conductor end not drawn: no wire, reference, stub or where-text"
    return "1 conductor end not drawn: its port is on no drawn page; give its device a place a page draws, or draw its unit"


def not_drawn_findings(model: Model, net: Netlist) -> tuple[Finding, ...]:
    """One finding per conductor end that no wire, reference, stub or where-text draws (R1573, R1617), then per ink run no conductor makes."""
    ends = (drawn_finding("CONNECTION_NOT_DRAWN", (net.ids[near],), _message(net, near)) for near, _ in _unmarked(model, net))
    return (*ends, *ink_without_conductor(model, net))
