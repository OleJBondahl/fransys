"""The connection verbs of `fr`: `series`, `parallel`, `mate`, `interlock`, `earth`, `pair` and the `layout` hints (AD2, R4634).

Each reads its home from its handles (`_home`), then works on that design's ledger.
"""

from typing import Final, cast

from fransys_author.errors import AuthorError
from fransys_author.surface._ends import Parallel
from fransys_author.surface._home import connector_functions, handles_of, home_of, listed_functions
from fransys_author.surface._links import engine_handle
from fransys_author.surface._pair import join_pair
from fransys_author.surface._series import wire_series
from fransys_author.surface._wire import WireArg, _port
from fransys_model.vocab import LIMITS
lazy from fransys_author.handles import Group, Terminal, TerminalBlock
lazy from fransys_author.surface._cable import Cable
lazy from fransys_author.surface._device import Device
lazy from fransys_author.surface._handles import Fn
lazy from fransys_model.layout import ConnectorView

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
    if len(members) > LIMITS.parallel_members:
        msg = f"fr.parallel got {len(members)} members, the limit is {LIMITS.parallel_members}; wire them as two groups"
        raise AuthorError(msg)
    return Parallel(members)


def mate(a: Device | Fn, b: Device | Fn) -> None:
    """Core: Plug connector `a` into connector `b`, in two different units; each mated pin prints its partner.

    Does not take pins, strings or terminals; a device needs exactly one function. A mate inside one unit is refused (`MATES_DISABLED`).
    """
    home_of("fr.mate", handles_of((a, b)))._engine.mate(engine_handle(a, "fr.mate"), engine_handle(b, "fr.mate"))


def interlock(a: Device, b: Device) -> None:
    """Core: State that a mechanical interlock keeps the devices `a` and `b` from closing together.

    Does not connect anything; a device has one coil, and both are devices of one unit. Each coil's tag names the other.
    """
    for device in (a, b):
        if not isinstance(device, Device):
            msg = f"fr.interlock takes two devices, got {type(device).__name__}: pass the device, not one of its functions"
            raise AuthorError(msg)
    if a._scope is not None and b._scope is not None and a._scope._unit != b._scope._unit:
        msg = "an interlock joins two devices of one unit: write fr.interlock in a unit that has both"
        raise AuthorError(msg)
    home_of("fr.interlock", handles_of((a, b)))._engine.interlock(a._item, b._item)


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
    def connector_view(view: ConnectorView, *connectors: object) -> None:
        """Draw connectors as `PINS` (single pins) or `BOX`, a device meaning all of its own; only schematic pages change."""
        home = home_of("fr.layout.connector_view", handles_of(connectors))
        home._engine.connector_view(view, [f for c in connectors for f in connector_functions(c)])

    @staticmethod
    def order(*things: object) -> None:
        """Advise that each neighbour pair of function groups, or of devices and functions, is drawn in this order.

        A device means all its circuits. Does not draw or place anything, and does not mix groups with devices.
        """
        engine = home_of("fr.layout.order", handles_of(things))._engine
        if any(isinstance(thing, Group) for thing in things):
            engine.order(*cast("tuple[Group, ...]", things))
        else:
            engine.order_items([listed_functions(thing) for thing in things])

    @staticmethod
    def sheet(*groups: Group, title: str | None = None) -> None:
        """Advise that the function groups stand together on a run of pages no other group's circuits enter.

        Does not name a page number. A run no page holds whole gives the WARNING SHEET_OVERFLOWS.
        """
        home_of("fr.layout.sheet", handles_of(groups), kind="group")._engine.sheet(*groups, title=title)


layout: Final = _LayoutVerbs()
