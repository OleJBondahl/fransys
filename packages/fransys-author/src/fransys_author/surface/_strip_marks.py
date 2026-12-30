"""What a strip's call marks: boundary terminals by index and bridges with no run (author-0038)."""

from typing import TYPE_CHECKING

from fransys_author._values import shown, whole
from fransys_author.errors import AuthorError, AuthorTypeError
from fransys_author.surface._runs import is_range
from fransys_model.elecdef import ConductorMark

if TYPE_CHECKING:
    from fransys_author.surface._strip import TerminalStrip

_PAIR = 2  # a bridge joins at least two terminals
Marks = bool | tuple[int, ...]
Bridged = bool | tuple[int, int] | tuple[tuple[int, int], ...]


def marked(spec: Marks, number: int) -> bool:
    """Whether terminal `number` is named by `spec`: `True` names every one."""
    return spec is True or (isinstance(spec, tuple) and number in spec)


def check_marks(tag: str, count: int | None, **specs: Marks) -> None:
    """Raise `AuthorError` for a tuple on a strip with no count or a number outside `1..count`."""
    if count is not None:
        whole(count, f"{tag}: count", 1)
    for keyword, spec in specs.items():
        if isinstance(spec, bool):
            continue
        if not isinstance(spec, tuple):
            msg = f"{tag}: {keyword}= takes True, False or a tuple of terminal numbers, got {shown(spec)}"
            raise AuthorTypeError(msg)
        if count is None:
            msg = f"{tag}: {keyword}={spec} names terminals by number, so give the strip a count"
            raise AuthorError(msg)
        for number in spec:
            if isinstance(number, bool) or not isinstance(number, int) or not 1 <= number <= count:
                msg = f"{tag}: {keyword}={spec} names terminal {number!r}, outside 1..{count}: name numbers from 1 to {count}"
                raise AuthorError(msg)


def check_run_marks(tag: str, strip_spec: tuple[Marks, Marks], *, interface: Marks, unused: Marks) -> None:
    """Raise when a run marks (`interface=True`, `unused=True`) a strip that already marks all."""
    if (interface or unused) and any(spec is True for spec in strip_spec):
        msg = (
            f"{tag}: the strip already marks every terminal as boundary, so the run's "
            "interface=/unused= repeats it: set it on the strip or on the run, not both"
        )
        raise AuthorError(msg)


def _ranges(tag: str, count: int | None, bridged: Bridged) -> tuple[tuple[int, int], ...]:
    """The `(first, last)` ranges `bridged` names, each checked; `()` for `False`."""
    if not isinstance(bridged, bool | tuple | list):
        msg = f"{tag}: bridged= takes True, False, (first, last) or a tuple of those, got {shown(bridged)}"
        raise AuthorTypeError(msg)
    if bridged is False:
        return ()
    if count is None:
        msg = f"{tag}: bridged= names terminals by number, so give the strip a count"
        raise AuthorError(msg)
    if bridged is True:
        if count < _PAIR:
            msg = f"{tag}: bridged=True needs a strip of at least 2 terminals, got a count of {count}"
            raise AuthorError(msg)
        return ((1, count),)
    pairs = (bridged,) if isinstance(bridged[0], int) else bridged
    return tuple(_one_range(tag, count, pair) for pair in pairs)


def _one_range(tag: str, count: int, pair: tuple[int, int]) -> tuple[int, int]:
    first, last = pair
    if not is_range(first, last, count):
        msg = f"{tag}: bridged={pair} needs 1 <= first < last <= {count}: a bridge joins neighbours, so number the new terminal next to its partner"
        raise AuthorError(msg)
    return first, last


def bridge_ranges(strip: TerminalStrip, bridged: Bridged) -> None:
    """Bridge each range of terminals of `strip`, each to the next; a refusal names the fix."""
    ranges = _ranges(strip._tag, strip._count, bridged)
    if strip._bridge is None:
        return
    for first, last in ranges:
        numbers = range(first, last + 1)
        strip._bridge(*(strip._terminal(number) for number in numbers))
        if strip._now() is not None:  # outside every block each terminal joins its first block
            strip._claim(*numbers)


def _check_mark(tag: str, rail: object) -> None:
    if not isinstance(rail, ConductorMark):
        msg = f"{tag}: rail= takes a conductor mark such as fr.L_PLUS, not {shown(rail)}"
        raise AuthorTypeError(msg)


def rail_numbers(tag: str, count: int | None, bridged: Bridged, *, rail: ConductorMark | None) -> range | None:
    """The terminal numbers `rail=` flags: the one bridged group, else a lone terminal; `None` for no flag.

    Raises `AuthorError` when the call names no one group: several ranges, an unbridged
    group of more than one terminal, or a strip with no count.
    """
    if rail is None:
        return None
    _check_mark(tag, rail)
    if count is None:
        msg = f"{tag}: rail= flags the terminals by number, so give it a count"
        raise AuthorError(msg)
    ranges = _ranges(tag, count, bridged)
    if len(ranges) > 1:
        msg = f"{tag}: rail= flags one group, and bridged names {len(ranges)} ranges: flag each group with run(..., rail=...)"
        raise AuthorError(msg)
    if ranges:
        return range(ranges[0][0], ranges[0][1] + 1)
    if count > 1:
        msg = f"{tag}: a rail is one bridged group: add bridged=True, or give a count of 1"
        raise AuthorError(msg)
    return range(1, 2)
