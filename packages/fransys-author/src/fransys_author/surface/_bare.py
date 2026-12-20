"""A series between two functions with no line side: pins pair in pin order (C6.2, author-0045)."""

from typing import TYPE_CHECKING, cast, override

from fransys_author.errors import AuthorError
from fransys_author.surface._handles import Fn, fn_label
from fransys_author.surface._pairing import End, Ends, SeriesElement, ends_of, label_of, split_pe
from fransys_model.derive import contact_kind_of, sideless_pins

if TYPE_CHECKING:
    from fransys_author.handles import Terminal
    from fransys_author.surface._ledger import Ledger

type _Pins = tuple[Terminal, ...]


class _Bare(SeriesElement):
    """A function whose pins stand as both its line and its load ends, in pin order.

    Does not pair anything: the series pairs this element's pins with the other end's.
    """

    def __init__(self, ports: _Pins) -> None:
        ends = tuple(End(port, None) for port in ports)
        self._ends = Ends(ends, ends)

    @override
    def _series_width(self) -> int:
        return len(self._ends.line)

    @override
    def _series_ends(self, design: Ledger, width: int | None) -> Ends:
        return self._ends


def _label(element: object) -> str:
    return fn_label(cast("Fn", element))


def _pins(design: Ledger, element: object) -> _Pins:
    """The pins of a function with no pole; empty for any other element."""
    if not isinstance(element, Fn) or contact_kind_of(element._fn.kind) == "co":
        return ()
    if ends_of(design._pairing_facts, element._fn, partless_ok=True).line:
        return ()
    return split_pe(element._fn.ports, label_of(element))[0]


def _in_pin_order(design: Ledger, ends: tuple[object, object], pins: tuple[_Pins, _Pins]) -> tuple[_Pins, _Pins]:
    """Both ends' pins in pin order; raise `derive`'s text when they cannot pair."""
    facts = design._pairing_facts
    by_id = [{facts.port_template(port).id: port for port in end} for end in pins]
    templates = [tuple(facts.port_template(port) for port in end) for end in pins]
    found = sideless_pins(_label(ends[0]), templates[0], _label(ends[1]), templates[1])
    if found.problem:
        raise AuthorError(found.problem)
    return (
        tuple(by_id[0][t.id] for t in found.first),
        tuple(by_id[1][t.id] for t in found.second),
    )


def bare_series(design: Ledger, elements: tuple[object, ...]) -> tuple[object, ...]:
    """`elements` with both end functions as pin-order elements when both have no pole.

    Any other function with no pole is left as it is, and raises "has no pole pair" when the series
    reads its ends: in the middle, or at one end against a supply, a rail or a function with poles.
    """
    ends = elements[0], elements[-1]
    pins = _pins(design, ends[0]), _pins(design, ends[1])
    if not all(pins):
        return elements
    first, second = _in_pin_order(design, ends, pins)
    return (_Bare(first), *elements[1:-1], _Bare(second))
