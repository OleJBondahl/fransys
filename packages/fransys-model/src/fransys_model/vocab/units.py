"""Vocabulary: a unit's interface."""

from fransys_model.kernel import AuthoringKey, Id, Value, record

from .core import Function, Terminal, Unit


@record(kind="boundary")
class Boundary:
    """A function that is part of a unit's interface.

    Example: `u.boundary(x1)` in `io_board` makes connector `X1` the board's
    interface. One function may be the boundary of several units, for a board
    connector that is also its cabinet's external connector.

    `name` is the NamedTuple field name the unit's interface gave this function, or None; it is
    for the box's name line.
    """

    id: Id[Boundary]
    key: AuthoringKey
    unit: Id[Unit]
    function: Id[Function]
    name: str | None = None
    ext: frozendict[str, Value] = frozendict()


@record(kind="unused_boundary")
class UnusedBoundary:
    """An integrator's declaration that a boundary function is left unconnected on purpose.

    Example: a cabinet's spare field terminal, declared via `unused=` on `d.add`.
    """

    id: Id[UnusedBoundary]
    key: AuthoringKey
    function: Id[Function]
    ext: frozendict[str, Value] = frozendict()


@record(kind="unused_port")
class UnusedTerminal:
    """A declaration that one port is left open on purpose.

    Example: a load's minus pin left open, declared via `d.unused(h1.minus)`.
    """

    id: Id[UnusedTerminal]
    key: AuthoringKey
    port: Id[Terminal]
    ext: frozendict[str, Value] = frozendict()
