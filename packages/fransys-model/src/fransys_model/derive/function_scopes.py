"""The drawing sets a function is drawn in: its own, and for a terminal each set its conductors reach.

A set is keyed `(unit, place)`: the unit of the function's item, else the unit a by-others item is
drawn with (BY-OTHERS-DRAWN-WITH), else the item's place, with the one unit whose strips feed the item
(R4078, R652). A terminal is also drawn in each set that wires it and stands at its own set's level or above.
"""

lazy from collections.abc import Iterable, Sequence

from fransys_model.kernel import DIGEST_CACHE_SIZE, digest_cached
from fransys_model.vocab.tables import conductors, functions, terminals
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab.core import Function, Terminal, Unit

from .document_fed import sole_feeders
from .document_sets import ScopeKey, printed_by_release, printing_document, scope_context
from .facts.conductor_unit import conductor_unit
from .facts.drawn_closure import drawn_groups
from .facts.mates import touching_pairs
from .facts.roles import function_role
from .facts.unit_index import boundary_owners, item_unit
from .facts.units import item_root, unit_encloses
from .far_pins import far_pins, less_mate_ends, reach
from .lookups import item_location, lowest_common_unit, unit_chain
from .placement_reads import function_item, function_ports
from .power import earth_lead, is_rail_terminal
from .rows_drawn import ConductorEnd

__all__ = ["ScopeKey", "function_abroad", "function_replicas", "function_scopes", "inner_wires", "prints_where", "scope_context"]


def port_scopes(model: Model, port: Id[Terminal]) -> frozenset[Id[Unit] | None]:
    """The units of the drawing sets that draw `port`'s function: the scopes a reader reads its symbol in."""
    return frozenset(scope_context(key) for key in function_scopes(model, terminals(model)[port].function))


def _wrote(model: Model, near: Id[Terminal], far: Id[Terminal]) -> list[Id[Unit] | None]:
    """The units the conductors between two drawn ports were written in; none for a trace or a mate."""
    return [conductor_unit(model, conductors(model)[e.conductor]) for e in reach(model, (near,)) if isinstance(e, ConductorEnd) and e.far == far]


def _above(model: Model, near: Id[Terminal], far: Id[Terminal], unit: Id[Unit]) -> ScopeKey | None:
    """The printed set of a unit above `unit` that wrote the conductor between two drawn ports (R7452)."""
    place = item_location(model, function_item(model, terminals(model)[near].function))
    keys = ((w, None if w else place) for w in _wrote(model, near, far) if unit_encloses(model, w, unit))
    return next((key for key in keys if printing_document(model, *key)), None)


def _own(model: Model, function: Id[Function]) -> ScopeKey:
    item = function_item(model, function)
    if unit := item_unit(model, item):
        return unit, None
    place = item_location(model, item)
    return next(iter(sole_feeders(model, item_root(model, item))), None), place


# the sets that draw a function; of them the replicas (lowest common unit sets) and those abroad (all, when its own set does not draw it)
type _Filed = tuple[tuple[ScopeKey, ...], frozenset[ScopeKey], frozenset[ScopeKey]]


@digest_cached(DIGEST_CACHE_SIZE)
def _filings(model: Model) -> frozendict[Id[Function], _Filed]:
    """Every function's `_Filed`, built once per model digest."""
    plugs: dict[Id[Function], list[Id[Terminal]]] = {}
    for outer, inner in touching_pairs(model):
        plugs.setdefault(terminals(model)[inner].function, []).append(outer)
    return frozendict({f: _file(model, f, plugs.get(f, ())) for f in functions(model)})


def _file(model: Model, function: Id[Function], plugs: Sequence[Id[Terminal]]) -> _Filed:
    own = _own(model, function)
    owners = boundary_owners(model).get(function, ())
    bounds = own[0] if own[0] in owners else next(iter(owners), None)
    terminal = function_role(model, function).terminal
    # a mate is no conductor: it makes no pin-cell replica, each side names its partner (MATE-PARTNER-REFERENCE)
    pairs = far_pins(model, function_ports(model, function))
    kept = pairs if terminal else less_mate_ends(model, pairs)
    wired = [far for _, far in kept]
    keys = [_far(model, bounds, near, far) for near, far in kept]
    replicas = [_replica(model, function, bounds, k) for k in keys]
    reached = _reached(model, own[0], keys, replicas) if terminal else list(filter(None, replicas))
    met = [_own(model, terminals(model)[p].function) for p in plugs]  # a board's connector is drawn in its plug's set too (UNIT-SCOPE)
    found = dict.fromkeys([own, *reached, *met])
    if _only_at_plug(model, own, met, function, wired) or (any(replicas) and is_rail_terminal(model, function_item(model, function))):
        del found[own]
    away = frozenset[ScopeKey]() if own in found else frozenset(found).difference(met)
    return tuple(found), frozenset(filter(None, replicas)), away


def _far(model: Model, bounds: Id[Unit] | None, near: Id[Terminal], far: Id[Terminal]) -> ScopeKey:
    """The set of `far`; of two pins of `bounds` wired from above it, the printed set of the writer."""
    other = terminals(model)[far].function
    written = _above(model, near, far, bounds) if bounds and bounds in boundary_owners(model).get(other, ()) else None
    return written or _own(model, other)


def _reached(model: Model, unit: Id[Unit] | None, keys: Sequence[ScopeKey], replicas: Sequence[ScopeKey | None]) -> list[ScopeKey]:
    """A terminal's other sets: its pin replicas, and those of its wires at its own set's level or above."""
    levels = (None, *(unit_chain(model, unit) if unit else ()))
    return [r or k for r, k in zip(replicas, keys, strict=True) if r or k[0] in levels]


def _only_at_plug(model: Model, own: ScopeKey, met: Sequence[ScopeKey], function: Id[Function], wired: Sequence[Id[Terminal]]) -> bool:
    """True for a board's connector with no document, no earth lead and no wire inside its unit: it is drawn only in its plug's set."""
    if not met or printing_document(model, *own) != printing_document(model, *met[0]):
        return False
    if any(earth_lead(model, (p,)) for p in function_ports(model, function)):
        return False
    return not any(item_unit(model, function_item(model, terminals(model)[far].function)) == own[0] for far in wired)


def _replica(model: Model, function: Id[Function], bounds: Id[Unit] | None, key: ScopeKey) -> ScopeKey | None:
    """The set that draws the pin replica of unit `bounds` for a far end filed in `key`: the two ends' lowest common unit set (REPLICA-SET).

    A released unit and a second unit at the design root share none: the pin's place's field set holds them, when a document prints it.
    """
    if unit_encloses(model, scope_context(key), bounds):
        return key
    common = lowest_common_unit(model, bounds, scope_context(key))
    if common is None and bounds and (printed_by_release(model, bounds) or printed_by_release(model, scope_context(key))):
        place = item_location(model, function_item(model, function))
        return (None, place) if printing_document(model, None, place) else None
    return None if common in (None, bounds) else (common, None)


def function_scopes(model: Model, function: Id[Function]) -> tuple[ScopeKey, ...]:
    """The `(unit, place)` sets that draw `function`, its own first, then each other one a terminal reaches.

    A terminal is drawn in a set of its own unit, of a unit holding it or of the top level (UNIT-SCOPE), and a unit's
    boundary pin in the lowest common unit set of each conductor's two ends
    (UNIT-BOUNDARY-PINS, REPLICA-SET; a released unit at the design root: its place's printed field set).
    A boundary rail terminal stands in those sets only: its own unit shows the rail as a power
    symbol. A conductor into a set it does not reach stays a stub.
    A far end always resolves to a port: freeze rejects a conductor whose end is not one.
    """
    return _filings(model)[function][0]


def function_replicas(model: Model, function: Id[Function]) -> frozenset[ScopeKey]:
    """The sets of `function`'s scopes that draw it as a unit boundary replica: a black box adds nothing to the page title."""
    return _filings(model)[function][1]


def prints_where(model: Model, ports: Iterable[Id[Terminal]]) -> bool:
    """Whether the symbol drawing `ports` prints a where-text: one of its functions is a terminal, or drawn as a unit boundary replica."""
    drawn = dict.fromkeys(terminals(model)[p].function for p in ports)
    return any(function_role(model, f).terminal or function_replicas(model, f) for f in drawn)


def function_abroad(model: Model, function: Id[Function]) -> frozenset[ScopeKey]:
    """The sets of `function`'s scopes, all of them, when its own set does not draw it; else none."""
    return _filings(model)[function][2]


def inner_wires(model: Model, context: Id[Unit] | None) -> tuple[tuple[Id[Terminal], ...], ...]:
    """The drawn groups a set drawn inside `context` leaves out: a unit's inner wire, its ends in one unit and homed in other sets."""
    found = []
    for group in drawn_groups(model):
        ends = {terminals(model)[p].function for p in group}
        units = {item_unit(model, function_item(model, f)) for f in ends}
        if pins := ends <= boundary_owners(model).keys():  # a wire written above counts between boundary pins, the pins a parent names
            units |= {*_wrote(model, group[0], group[-1])}
        above = pins and context and _above(model, group[0], group[-1], context)  # then a unit's set leaves it out (UNIT-SCOPE)
        if above or (len(units) == 1 and None not in units and all(scope_context(_own(model, f)) != context for f in ends)):
            found.append(group)
    return tuple(found)
