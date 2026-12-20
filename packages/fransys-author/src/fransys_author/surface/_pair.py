"""The body of `fr.pair`: a cable joins two ends pin for pin, with no line/load direction."""

from typing import TYPE_CHECKING, cast

from fransys_author.errors import AuthorError
from fransys_author.handles import Terminal, TerminalBlock
from fransys_author.surface._cable import Cable
from fransys_author.surface._fixed import FixedTerminals, fixed
from fransys_author.surface._handles import Fn
from fransys_author.surface._pairing import End, Ends, label_of, split_pe
from fransys_author.surface._pin_tuple import is_pin_tuple, pin_tuple

if TYPE_CHECKING:
    from fransys_author.surface._ledger import Ledger

_HOW = (
    "name its pins: `x8[1:3]` or `x8[1]` for terminals, `b1.sig` for a function, "
    "`b1.sig[1]` for a pin, `(b1.sig[1], b1.sig[2])` or `b1.sig.terminals[:2]` for a tuple of pins"
)


def _held(end: object) -> FixedTerminals | None:
    """`end` as fixed terminals (`x8[1:3]`, one terminal, a tuple of terminals), else `None`."""
    if isinstance(end, FixedTerminals):
        return end
    if isinstance(end, TerminalBlock) or (isinstance(end, tuple) and end and all(isinstance(t, TerminalBlock) for t in end)):
        return fixed(end)
    return None


def _pins(design: Ledger, end: object) -> tuple[Terminal, ...]:
    """The pins `end` offers in order: a function's `Fn.terminals`, a terminal's field side."""
    if isinstance(end, Fn):
        return end.terminals
    if isinstance(end, Terminal) or is_pin_tuple(end):
        pins = cast("tuple[Terminal, ...]", end if isinstance(end, tuple) else (end,))
        return tuple(e.port for e in pin_tuple(pins)._series_ends(design, None).load)
    if (held := _held(end)) is not None:
        return tuple(e.port for e in held._series_ends(design, None).load)
    msg = f"fr.pair takes terminals, a function or pins at each end, not {type(end).__name__}: {_HOW}"
    raise AuthorError(msg)


def _ends(pins: tuple[Terminal, ...], owner: object, *, load: bool) -> Ends:
    """`pins` as one side's ends: a protective pin is the side's `Ends.pe`, the rest pair pin for pin."""
    kept, pe = split_pe(pins, label_of(owner))
    ends = tuple(End(p, None) for p in kept)
    return Ends((), ends, pe) if load else Ends(ends, (), pe)


def join_pair(design: Ledger, a: object, cable: Cable, b: object) -> None:
    """Join `a` to `b` through `cable`, pin for pin: the body of `fr.pair`."""
    if not isinstance(cable, Cable):
        msg = (
            f"fr.pair(a, cable, b) takes a cable in the middle, not {type(cable).__name__}: "
            "add one with d.cable(...), or use fr.series for other elements"
        )
        raise AuthorError(msg)
    first, last = _pins(design, a), _pins(design, b)
    cable._series_between(
        design,
        (a, _ends(first, a, load=True)),
        (b, _ends(last, b, load=False)),
        "fr.pair",
    )
