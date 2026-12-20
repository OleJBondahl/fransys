"""A series' protective core: who carried it, and the earthing of a landing end (author-0044)."""

from typing import TYPE_CHECKING

from fransys_author._earth_net import earth_net
from fransys_author._keys import scoped
from fransys_author._origin import caller_origin
from fransys_author.errors import AuthorError
from fransys_author.handles import Terminal
from fransys_author.surface._ends import Parallel

if TYPE_CHECKING:
    from fransys_author.surface._ledger import Ledger


def element_name(element: object) -> str:
    """The label a series element prints in a message: its tag, name or label."""
    if isinstance(element, Parallel):
        return "(" + " | ".join(element_name(member) for member in element._members) + ")"
    for attr in ("_label", "_tag", "_name"):
        text = getattr(element, attr, None)
        if text:
            return str(text)
    return type(element).__name__


def series_name(elements: tuple[object, ...]) -> str:
    """The call as the engineer wrote it, `fr.series(400V, Q0, W1, M1)`, for a message."""
    return f"fr.series({', '.join(element_name(element) for element in elements)})"


def refuse_carried(design: Ledger | None, ports: tuple[Terminal, ...]) -> None:
    """Raise when a port already took a series' protective core, naming that series."""
    carried = {} if design is None else design._carried
    for port in ports:
        if port.id in carried:
            label, series = carried[port.id]
            msg = f"{label} already has the protective core that {series} landed on it"
            raise AuthorError(msg)


def refuse_repeated(elements: tuple[object, ...]) -> None:
    """Raise when one terminal stands twice in a series: a pin joins its neighbours once."""
    seen: set[object] = set()
    for element in elements:
        if isinstance(element, Terminal):
            if element.id in seen:
                msg = f"{element_name(element)} stands twice in {series_name(elements)}: name each terminal once, or make it a second fr.series"
                raise AuthorError(msg)
            seen.add(element.id)


def earth_pin(design: Ledger, port: Terminal) -> None:
    """Join `port` to the `PE` net alone, as `fr.earth` does; one net per pin."""
    net = earth_net(scoped(port.key, "pe"), (port.id,))
    design._engine._design._add(net, caller_origin())
