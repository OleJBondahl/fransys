"""What a drawn id names: its tag, and the source lines behind it; also the call frame a record was authored in.

Stack introspection of frames already in memory, not I/O: free per public call, no extra cost.
"""

from contextlib import suppress
lazy from typing import Any

from fransys_author import caller_origin as _caller_origin
lazy from fransys_author.surface import Cable, Device, Terminal, TerminalBlock

from fransys_model.derive import drawn_conductors_of, port_designation, printed_designation
from fransys_model.kernel import SchemaError, render_id
lazy from fransys_model.kernel import Id, Model, Origin

from .errors import FransysError
lazy from .pipeline import BuildResult

_PACKAGES = frozenset({"fransys"})


def caller_origin() -> Origin:
    """The file and line of the first frame whose module is not `fransys` itself.

    This wrapper's own frame is `fransys`, so the shared walk starts past it; a frame that sets
    `__tracebackhide__` is skipped too.
    """
    return _caller_origin(_PACKAGES)


def _record_of(model: Model, text: str) -> Id[Any] | None:
    """The record a `data-*` value of a page SVG names, else `None`."""
    return {render_id(i): i for i in model.origins}.get(text)


def tag(result: BuildResult, thing: Device | Terminal | TerminalBlock | Cable | str) -> str:
    """Read: the tag of a device, terminal or cable as the drawings of the whole design print it, such as `-U1-K1`.

    `thing` is a device, terminal or cable handle, or a `data-item` or `data-port` value of a page SVG, as a `result.drawings` row lists.
    A unit's own documents print it without the unit's part. A thing that prints no tag, or other text, raises `FransysError`.
    Does not take a function or a group, and writes nothing.
    """
    model = result.model
    found = _record_of(model, thing) if isinstance(thing, str) else getattr(thing, "id", None)  # a strip has none
    named = repr(thing) if isinstance(thing, str) else f"this {type(thing).__name__}"
    if found is not None:
        for printed in (printed_designation, port_designation):
            with suppress(SchemaError):  # each refuses an id that is not its kind, and a thing that prints no designation
                return printed(model, found)
    msg = f"{named} has no tag: give a device, terminal or cable handle, or a data-item or data-port value"
    raise FransysError(msg)


def origin(result: BuildResult, text: str) -> tuple[Origin, ...]:
    """Read: the source lines behind a `data-item`, `data-function`, `data-group` or `data-port` value of a page SVG.

    The record's line, then for a port its net's wiring lines. Other text raises `FransysError`.
    Does not take a designation or a drawn `id`, and writes nothing.
    """
    model = result.model
    found = _record_of(model, text)
    if found is None:
        msg = f"{text!r} names no record of this build: give a data-item, data-function, data-group or data-port value"
        raise FransysError(msg)
    made = drawn_conductors_of(model, found)  # none for an id that is no port
    return tuple(dict.fromkeys(model.origins[i] for i in (found, *made)))
