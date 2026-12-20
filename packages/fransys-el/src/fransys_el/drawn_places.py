"""Where a drawn finding stands: the page's drawing set and the ports of the net at its point (FINDING-SUBJECT-NAMES-UNIT).

A finding names the page, the drawing set (the printer gives its unit's designation) and the ports an
engineer finds the place by. A net is keyed by `net_text`, as a wire spells it (R5619).
"""

from collections import defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING, NamedTuple

from fransys_model.layout import Page, layout_of

from .drawn_finding import drawn_finding
from .drawn_identity import net_text

if TYPE_CHECKING:
    from fransys_model.kernel import Finding, Id, Model
    from fransys_model.layout import DrawingSet
    from fransys_model.vocab import Terminal

    from .drawn_netlist import Netlist

__all__ = ["Places", "Spot", "finding_at", "finding_named", "places_of"]

XY = tuple[int, int]
_CAP = 4


class Spot(NamedTuple):
    """A point of a wire: the wire's core net and the point."""

    net: str
    at: XY


@dataclass(frozen=True)
class Places:
    """Each page's drawing set, the ports standing at each point and each net's ports; built once per sweep."""

    sets: dict[Id[Page], Id[DrawingSet]]
    at: dict[tuple[Id[Page], XY], tuple[Id[Terminal], ...]]
    ports: dict[str, tuple[Id[Terminal], ...]]


def finding_named(places: Places, code: str, page: Id[Page], message: str, ports: tuple[Id[Terminal], ...] = ()) -> Finding:
    """The finding of `code` on `page` naming the page, its set and `ports`."""
    return drawn_finding(code, (page, places.sets[page], *ports), message)


def finding_at(places: Places, code: str, page: Id[Page], message: str, spot: Spot | None = None) -> Finding:
    """The finding of `code` on `page`: the page, its set and the ports at the spot, else the ports of the wire's net (at most `_CAP`).

    A wire net that no port carries is a KeyError (R5593).
    """
    if spot is None:
        return finding_named(places, code, page, message)
    of_net = places.ports[spot.net][:_CAP]
    return finding_named(places, code, page, message, places.at.get((page, spot.at)) or of_net)


def places_of(model: Model, net: Netlist) -> Places:
    """The `Places` of the netlist `net`."""
    sets = {page: record.drawing_set for page, record in layout_of(model, Page).items() if page in net.pages}
    at: dict[tuple[Id[Page], XY], list[Id[Terminal]]] = defaultdict(list)
    for port, spots in net.placed.items():
        for page, point in spots:
            at[(page, point)].append(net.ids[port])
    ports: dict[str, list[Id[Terminal]]] = defaultdict(list)
    for one in net.ids.values():
        ports[net_text(model, one)].append(one)
    return Places({**sets}, {k: tuple(v) for k, v in at.items()}, {k: tuple(v) for k, v in ports.items()})
