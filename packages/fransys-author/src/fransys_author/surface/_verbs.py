"""The connection verbs of `fr`: `series`, `parallel`, `mate`, `earth`, `pair` and the `layout` hints (AD2, R4634).

Each reads its home from its handles (`_home`), then works on that design's ledger.
"""

from typing import Final

from fransys_author.errors import AuthorError
from fransys_author.surface._ends import Parallel
from fransys_author.surface._home import handles_of, home_of
from fransys_author.surface._links import engine_handle
from fransys_author.surface._pair import join_pair
from fransys_author.surface._series import wire_series
from fransys_author.surface._wire import WireArg, _port
lazy from fransys_author.handles import Group, Terminal, TerminalBlock
lazy from fransys_author.surface._cable import Cable
lazy from fransys_author.surface._device import Device
lazy from fransys_author.surface._handles import Fn

_MINIMUM: Final = 2


def series(*elements: object, wire: WireArg = None, node: str | None = None) -> None:
    """Core: Wire the elements end to end: each one's load to the next one's line, one wire per pole.

    `wire=` is a size, a table of rows, one `(colour, size)`, or one per pole in a tuple;
    `fr.BUSBAR` joins by a link of that kind: no wire, the pins share a net.
    `node=` names the node the wired pins belong to; every call naming it adds to the one net.
    The handles must belong to one design, or to a unit's interface strip and its container's.
    Does not create devices or decide the drawing.
    """
    if len(elements) < _MINIMUM:
        msg = f"fr.series joins at least {_MINIMUM} elements, got {len(elements)}"
        raise AuthorError(msg)
    wire_series(home_of("fr.series", handles_of(elements)), elements, wire, node)


def parallel(*members: object) -> Parallel:
    """Core: Group `members` so a series puts each between the previous load and the next line.

    Does not connect anything by itself.
    """
    if len(members) < _MINIMUM:
        msg = f"fr.parallel groups at least {_MINIMUM} members, got {len(members)}"
        raise AuthorError(msg)
    return Parallel(members)


def mate(a: Device | Fn, b: Device | Fn) -> None:
    """Core: Plug connector `a` into connector `b`, in two different units; each mated pin prints its partner.

    Does not take pins, strings or terminals; a device needs exactly one function. A mate inside one unit is refused (`MATES_DISABLED`).
    """
    home_of("fr.mate", handles_of((a, b)))._engine.mate(engine_handle(a, "fr.mate"), engine_handle(b, "fr.mate"))


def earth(*pins: Terminal | TerminalBlock) -> None:
    """Core: Join the pins to protective earth, one `PE` net.

    Does not take a name or a net kind; a terminal lands on its inner side. A later call in
    the same design adds its pins to that design's one `PE` net.
    """
    if not pins:
        msg = "fr.earth joins at least one pin, got none"
        raise AuthorError(msg)
    home = home_of("fr.earth", handles_of(pins))
    home._engine.earth(*[_port(home, pin) for pin in pins])


def pair(a: object, cable: Cable, b: object) -> None:
    """Core: Join `a` to `b` through `cable`, pin for pin: core i joins `a`'s pin i to `b`'s pin i.

    An end is terminals (`x8[1:3]`), a function (`b1.sig`) or pins (`b1.sig.terminals[:2]`).
    Does not read a side, take `wire=`, or accept a strip or a device.
    """
    join_pair(home_of("fr.pair", handles_of((a, cable, b))), a, cable, b)


class _LayoutVerbs:
    """`fr.layout`: the layout advice that reads its home from its handles."""

    @staticmethod
    def order(*groups: Group) -> None:
        """Advise that each neighbour pair of function groups is drawn in this order.

        Does not draw or place anything: it only advises the layout engine.
        """
        home_of("fr.layout.order", handles_of(groups))._engine.order(*groups)

    @staticmethod
    def break_before(group: Group) -> None:
        """Advise that function group `group` starts a page; the layout places the rest.

        Does not name a page number: the page cut still decides every other break.
        """
        home_of("fr.layout.break_before", handles_of((group,)))._engine.break_before(group)

    @staticmethod
    def keep_together(*groups: Group) -> None:
        """Advise that the function groups stay on one page; the layout places the rest.

        Does not name a page number. A group no page holds stays loose and gives the WARNING KEEP_TOGETHER_SPLIT.
        """
        home_of("fr.layout.keep_together", handles_of(groups))._engine.keep_together(*groups)


layout: Final = _LayoutVerbs()
