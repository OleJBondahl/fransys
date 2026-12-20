"""The refusal of a PLC module passed whole to a series (decision plc-channel-not-fixed).

Every PLC channel is a fixed pin. A path that ends at the module wants an input, a path that starts at
it an output; the kind comes from the request on a function of the path, else from the module's only
kind for that direction. The refusal names the call and the lowest free pin to write instead.
"""

from typing import TYPE_CHECKING, NoReturn, cast

from fransys_author._origin import caller_origin
from fransys_author.errors import AuthorError
from fransys_author.surface._device import Device
from fransys_author.surface._ends import Parallel
from fransys_author.surface._handles import Fn, fn_label
from fransys_model.derive import channel_takes, plc_channel_tie, signal_kind
lazy from fransys_model.elecdef import Signal

if TYPE_CHECKING:
    from fransys_author.handles import Fn as EngineFn
    from fransys_author.surface._ledger import Ledger
    from fransys_author.surface._pairing import PartFacts
    from fransys_model.kernel import Id
    from fransys_model.vocab import Function, PlcChannelFacet, PlcRequestFacet

_INPUTS = ("digital_in", "analogue_in")
_SHORT = {"di": "DI", "do": "DO", "ai_current": "AI", "ao_current": "AO"}


def _channels(facts: PartFacts, device: Device) -> list[tuple[PlcChannelFacet, EngineFn]]:
    """The channel functions of `device` as (facts, function), in `plc_channel_tie` order."""
    found = []
    for fn in device._item.functions:
        facet = facts.channel(fn)
        if facet is not None:
            found.append((facet, fn))
    return sorted(found, key=lambda c: plc_channel_tie(c[0].channel, cast("Function", c[1])))


def _spell(signal: Signal) -> str:
    return f"fr.{_SHORT[signal.name.lower()]}" if signal.name.lower() in _SHORT else signal.name.lower()


def _requested(elements: tuple[object, ...], index: int, asks: dict[Id[Function], PlcRequestFacet]) -> PlcRequestFacet | None:
    """The request on the function of the path nearest the module, else `None`."""
    near = elements[1:] if index == 0 else reversed(elements[:index])
    return next((asks[e._fn.id] for e in near if isinstance(e, Fn) and e._fn.id in asks and asks[e._fn.id].signal is not None), None)


def _kind(label: str, way: str, kinds: list[Signal], asked: PlcRequestFacet | None) -> Signal:
    """The signal this path takes: the requested one, else the module's only one this way."""
    signal = None if asked is None else asked.signal
    if asked is not None and signal is not None and signal not in kinds:
        have = ", ".join(k.name.lower() for k in kinds) or "none"
        msg = f"{label} has no {signal.name.lower()} {way} for the request {asked.signal_name!r}; its {way}s: {have}"
        raise AuthorError(msg)
    if signal is not None:
        return signal
    if len(kinds) == 1:
        return kinds[0]
    if not kinds:
        msg = f"{label} has no PLC {way}, and this path needs one"
        raise AuthorError(msg)
    spoken = " or ".join(f".plc({_spell(k)}, name)" for k in kinds)
    msg = f"{label} has {' and '.join(k.name.lower() for k in kinds)} {way}s: request one on a function of the path first, {spoken}"
    raise AuthorError(msg)


def _take(design: Ledger, device: Device, elements: tuple[object, ...], index: int) -> NoReturn:
    """Refuse the module at `index`: a series picks no channel, it names the lowest free pin."""
    if 0 < index < len(elements) - 1:
        msg = f"{device._label} is in the middle of a path: a PLC module ends a path (an input) or starts one (an output)"
        raise AuthorError(msg)
    facts = design._pairing_facts
    every = _channels(facts, device)
    inward = index != 0
    kinds = sorted(
        {c.signal for c, _ in every if (signal_kind(c.signal).value in _INPUTS) == inward},
        key=lambda s: s.name,
    )
    way = "input" if inward else "output"
    signal = _kind(device._label, way, kinds, _requested(elements, index, facts.requests()))
    free = [f for c, f in every if channel_takes(c, signal) and f.id not in design._taken_channels]
    if not free:
        msg = f"every {signal.name.lower()} channel of {device._label} is taken: use another module"
        raise AuthorError(msg)
    _name_pin(device, free[0])


def _name_pin(device: Device, pin: EngineFn) -> NoReturn:
    """Refuse the series and name `pin`, the lowest free one."""
    origin = caller_origin()
    msg = (
        f"PLC_CHANNEL_NOT_FIXED: {device._label} at {origin.file}:{origin.line} is picked by series order; "
        f"write the pin: {fn_label(Fn(device._label, pin, device._scope))}"
    )
    raise AuthorError(msg)


def _fixed(element: object) -> list[Fn]:
    """The functions `element` names, looking inside a `fr.parallel`."""
    if isinstance(element, Parallel):
        return [fn for member in element._members for fn in _fixed(member)]
    return [element] if isinstance(element, Fn) else []


def take_channels(design: Ledger, elements: tuple[object, ...]) -> tuple[object, ...]:
    """`elements` with each fixed channel taken; a PLC module passed whole raises (`_take`)."""
    facts = design._pairing_facts
    for fn in (fn for element in elements for fn in _fixed(element)):
        if facts.channel(fn._fn) is not None:
            design._taken_channels.add(fn._fn.id)
    for i, e in enumerate(elements):
        if isinstance(e, Device) and _channels(facts, e):
            _take(design, e, elements, i)
    return elements
