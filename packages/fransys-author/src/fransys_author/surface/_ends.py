"""What each kind of series element offers: its ends, its width, and the `Parallel` handle."""

from typing import TYPE_CHECKING, Any, cast, override

from fransys_author.errors import AuthorError
from fransys_author.handles import Terminal, TerminalBlock
from fransys_author.surface._carrier import carrier_function
from fransys_author.surface._device import Device
from fransys_author.surface._fixed import fixed, side_ends
from fransys_author.surface._handles import Fn
from fransys_author.surface._pairing import End, Ends, SeriesElement, SeriesPart, ends_of, poles
from fransys_author.surface._partless_end import box_ends
from fransys_author.surface._pin_tuple import is_mixed_tuple, is_pin_tuple, pin_tuple
from fransys_author.surface._throws import whole_changeover
from fransys_model.derive import contact_kind_of

if TYPE_CHECKING:
    from fransys_author.surface._ledger import Ledger

_ALLOWED = (
    "a device, a function, a pin or a tuple of pins, a supply or rail, a terminal strip, fixed terminals (x1[3], x1[1:4]), a cable or a parallel"
)


class Parallel(SeriesElement):
    """Members sharing one place in a series, each from the previous load to the next line.

    Does not connect anything by itself: the series wires its members.
    """

    def __init__(self, members: tuple[object, ...]) -> None:
        """Hold `members`; `fr.parallel` makes these."""
        self._members = members

    def _branches(self, design: Ledger, width: int | None) -> list[Ends]:
        return [end for member in self._members for end in branches(design, member, width)]

    @override
    def _series_ends(self, design: Ledger, width: int | None) -> Ends:
        """The first member's ends; the series reads every member through `branches`."""
        return self._branches(design, width)[0]


def _fn_ends(design: Ledger, fn: Fn) -> Ends:
    if contact_kind_of(fn._fn.kind) == "co":
        raise whole_changeover(fn._label, fn._fn)
    ends = ends_of(design._pairing_facts, fn._fn, partless_ok=True)
    if not ends.line:
        where = f"{fn._label}.{fn._fn.name}"
        msg = (
            f"{where} has no line/load pole pair, so a bare function end cannot pair its pins by "
            f"position: name them with `{where.lower()}.terminals` (connector order, or a slice of "
            f"it), or wire them with fr.series(pin, pin, wire=...)"
        )
        raise AuthorError(msg)
    return ends


def _mixed_ends(design: Ledger, items: tuple[Fn | Terminal, ...]) -> Ends:
    """The ends of `(L, N)`: a one-pole function gives its pole pair, a pin stands as both."""
    found = [_one_pole(design, item) if isinstance(item, Fn) else _pin(item) for item in items]
    return Ends(tuple(e.line[0] for e in found), tuple(e.load[0] for e in found))


def _pin(pin: Terminal) -> Ends:
    end = (End(pin, None),)
    return Ends(end, end)


def _one_pole(design: Ledger, fn: Fn) -> Ends:
    ends = _fn_ends(design, fn)
    if len(ends.line) != 1:
        where = f"{fn._label}.{fn._fn.name}"
        msg = (
            f"a tuple in a series takes one-pole functions and pins; {where} has "
            f"{len(ends.line)} poles: put it alone, or name its poles with {where.lower()}.pole(n)"
        )
        raise AuthorError(msg)
    return ends


def _device_ends(design: Ledger, device: Device, width: int | None) -> Ends:
    """The ends of the one function of `device` that has `width` poles."""
    facts = design._pairing_facts
    if all(facts.partless(f) for f in device._item.functions):
        return box_ends(facts, device._label, list(device._item.functions), width)
    fn = carrier_function(list(device._item.functions), lambda f: len(poles(facts, f)), width, device._label)
    return ends_of(facts, fn)


def _tuple_ends(design: Ledger, element: TerminalBlock | tuple[Any, ...], width: int | None) -> Ends:
    """The ends of a terminal or a tuple: pins, functions and pins, or fixed terminals."""
    if is_pin_tuple(element):
        return pin_tuple(cast("tuple[Terminal, ...]", element))._series_ends(design, width)
    if is_mixed_tuple(element):
        return _mixed_ends(design, cast("tuple[Fn | Terminal, ...]", element))
    return fixed(element)._series_ends(design, width)


def _ends_for(design: Ledger, element: object, width: int | None) -> Ends:
    if isinstance(element, Terminal):
        return side_ends(design, element) or pin_tuple((element,))._series_ends(design, width)
    if isinstance(element, TerminalBlock | tuple):
        return _tuple_ends(design, element, width)
    if isinstance(element, Fn):
        return _fn_ends(design, element)
    if isinstance(element, Device):
        return _device_ends(design, element, width)
    if not isinstance(element, SeriesElement):
        msg = f"a series takes {_ALLOWED}, not {type(element).__name__}"
        raise AuthorError(msg)
    return element._series_ends(design, width)


def branches(design: Ledger, element: object, width: int | None) -> list[Ends]:
    """The ends of `element` at `width`: one set, or one per member of a `Parallel`."""
    if isinstance(element, Parallel):
        return element._branches(design, width)
    return [_ends_for(design, element, width)]


def width_of(design: Ledger, element: object) -> int | None:
    """The width `element` sets for its series, `None` when it sets none."""
    if isinstance(element, Fn):
        return len(_fn_ends(design, element).line)
    if is_pin_tuple(element):
        return pin_tuple(cast("tuple[Terminal, ...]", element))._series_width()
    if is_mixed_tuple(element):
        return len(cast("tuple[object, ...]", element))
    if isinstance(element, TerminalBlock | tuple):
        return fixed(element)._series_width()
    return element._series_width() if isinstance(element, SeriesPart) else None
