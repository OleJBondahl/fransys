"""The home of an `fr` verb: the one design scope its handles belong to (AD2, R4637, R4679)."""

from typing import TYPE_CHECKING, Any, Final, cast

from fransys_author.errors import AuthorError
from fransys_author.handles import Terminal
from fransys_author.surface._boundary_names import _field_functions
from fransys_author.surface._cable import Cable
from fransys_author.surface._ends import Parallel
from fransys_author.surface._fixed import FixedTerminals
from fransys_author.surface._supply_rails import SupplyRail, _Rails
from fransys_author.surface._throws import Throw
from fransys_model.derive import connector_ids

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

    from fransys_author.design import Scope
    from fransys_author.surface._ledger import Ledger


_PARTS: Final = (
    (tuple | list, lambda e: e),
    (Parallel, lambda e: e._members),
    (_Rails, lambda e: [rail.pin for rail in e._rails]),
    (SupplyRail, lambda e: [e.pin]),
    (Throw, lambda e: [port for fn in e._fns for port in fn.ports]),
    (FixedTerminals, lambda e: e._terminals),
)


def _parts(element: object) -> Iterable[object] | None:
    """The handles inside a grouping argument (a tuple, a group, a supply, a throw, fixed terminals), else `None`."""
    return next((held(element) for kind, held in _PARTS if isinstance(element, kind)), None)


def handles_of(element: object) -> Iterator[object]:
    """Every handle one verb argument carries, grouping arguments opened; an argument with none yields none."""
    if (inner := _parts(element)) is not None:
        for part in inner:
            yield from handles_of(part)
    elif getattr(element, "_ledger" if isinstance(element, Cable) else "_scope", None) is not None:
        yield element


def _scope_of(handle: object) -> Scope:
    """The engine scope that made `handle` (a cable: its ledger's)."""
    scope = cast("Any", handle)._ledger._engine if isinstance(handle, Cable) else getattr(handle, "_scope", None)
    return cast("Scope", scope)


def _name(ledger: Ledger) -> str:
    return "/".join(ledger._engine._prefix) or "the top-level design"


def _label(handle: object) -> str:
    return str(getattr(handle, "designation", None) or getattr(handle, "name", None) or type(handle).__name__)


def _functions(handle: object, scope: Scope) -> set[object]:
    """The ids of the functions `handle` names; none for a handle that names no function (a cable)."""
    if isinstance(handle, Terminal):
        return {cast("Any", scope._design._draft.record_of(handle.id)).function}
    return {function.id for function in _field_functions(handle, "an fr verb")}


def connector_functions(handle: object) -> frozenset[Any]:
    """The ids of the connector functions `handle` names; a handle with none is an AuthorError."""
    scope = _scope_of(handle)
    if found := connector_ids(cast("Any", [scope._design._draft.record_of(f) for f in cast("set[Any]", _functions(handle, scope))])):
        return found
    msg = f"fr.layout.connector_view: {_label(handle)} is no connector and has none: pass a connector function, or a device that has one"
    raise AuthorError(msg)


def listed_functions(handle: object) -> tuple[Any, ...]:
    """The ids of the functions `handle` names, as it holds them, a device all of its own; a handle with none is an AuthorError."""
    if scope := cast("Scope | None", getattr(handle, "_scope", None)):
        if isinstance(handle, Terminal):
            return tuple(_functions(handle, scope))
        if found := tuple(function.id for function in _field_functions(handle, "fr.layout.order")):
            return found
    msg = f"fr.layout.order takes group handles, or device and function handles, got {_label(handle)} with no function"
    raise AuthorError(msg)


def _ledger_of(call: str, handle: object) -> Ledger:
    """The ledger `handle` counts for: the container of each unit whose interface holds its function, else its own."""
    scope = _scope_of(handle)
    ledger = cast("Ledger | None", scope._ledger)
    if ledger is None:
        msg = f"{call}: a handle comes from an engine scope with no fr.design"
        raise AuthorError(msg)
    held = _functions(handle, scope)
    while (container := ledger.container) is not None and held and held <= ledger.interface:
        ledger = container
    return ledger


def home_of(call: str, handles: Iterable[object], *, kind: str = "handle") -> Ledger:
    """The ledger of the one design `handles` belong to; only a direct child unit's interface counts as its container's (R4679).

    Raises when no handle names a design, or when handles of two designs are mixed.
    """
    seen: dict[int, tuple[Ledger, object]] = {}
    for handle in handles:
        ledger = _ledger_of(call, handle)
        seen.setdefault(id(ledger), (ledger, handle))
    if not seen:
        msg = f"{call} takes at least one {kind}, none given"
        raise AuthorError(msg)
    if len(seen) == 1:
        return next(iter(seen.values()))[0]
    names = ", ".join(f"{_label(handle)} of {_name(ledger)}" for ledger, handle in seen.values())
    unit = next((_name(ledger) for ledger, _ in seen.values() if ledger.container is not None), "the unit")
    msg = (
        f"{call} joins handles of different designs: {names}. A call takes the handles of one design, "
        f"or a unit's interface strip with its container's; connect through {unit}'s interface strip, "
        "and wire each unit's own pins in the unit's build function"
    )
    raise AuthorError(msg)
