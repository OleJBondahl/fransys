"""Where a record was authored: the first call frame outside this package, and the lines behind a drawn id.

Stack introspection of frames already in memory, not I/O: free per public call, no extra cost.
"""

from fransys_author import caller_origin as _caller_origin

from fransys_model.derive import drawn_conductors_of
from fransys_model.kernel import render_id
lazy from fransys_model.kernel import Origin

from .errors import FransysError
lazy from .pipeline import BuildResult

_PACKAGES = frozenset({"fransys"})


def caller_origin() -> Origin:
    """The file and line of the first frame whose module is not `fransys` itself.

    This wrapper's own frame is `fransys`, so the shared walk starts past it; a frame that sets
    `__tracebackhide__` is skipped too.
    """
    return _caller_origin(_PACKAGES)


def origin(result: BuildResult, text: str) -> tuple[Origin, ...]:
    """Read: the source lines behind a `data-item`, `data-function`, `data-group` or `data-port` value of a page SVG.

    The record's line, then for a port its net's wiring lines. Other text raises `FransysError`.
    Does not take a designation or a drawn `id`, and writes nothing.
    """
    model = result.model
    found = {render_id(i): i for i in model.origins}.get(text)
    if found is None:
        msg = f"{text!r} names no record of this build: give a data-item, data-function, data-group or data-port value"
        raise FransysError(msg)
    made = drawn_conductors_of(model, found)  # none for an id that is no port
    return tuple(dict.fromkeys(model.origins[i] for i in (found, *made)))
