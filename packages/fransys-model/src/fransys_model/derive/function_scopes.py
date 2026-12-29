"""The drawing sets a function is drawn in: its own, and for a terminal each set its conductors reach.

A set is keyed `(unit, place)`: the unit of the function's item, else the unit a by-others item is
drawn with (BY-OTHERS-DRAWN-WITH), else the item's place, with the unit whose strips feed the item
when a printed unit does (R4078, R652).
A terminal wired to functions of other sets in its own document is drawn in each of them.
"""

from fransys_model.kernel import DIGEST_CACHE_SIZE, digest_cached
from fransys_model.vocab.tables import functions, terminals
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab.core import Function, Terminal, Unit

from .document_fed import printed_feeders
from .document_sets import ScopeKey, printed_by_release, printing_document, scope_context
from .facts.drawn_closure import drawn_groups
from .facts.roles import function_role
from .facts.unit_index import boundary_owners, item_unit
from .facts.units import item_root, unit_encloses
from .far_pins import far_pins
from .indexes import build_indexes
from .lookups import item_location, lowest_common_unit
from .placement_reads import function_item, function_ports
from .power import is_rail_terminal

__all__ = ["ScopeKey", "function_abroad", "function_replicas", "function_scopes", "inner_wires", "prints_where", "scope_context"]


def port_scopes(model: Model, port: Id[Terminal]) -> frozenset[Id[Unit] | None]:
    """The units of the drawing sets that draw `port`'s function: the scopes a reader reads its symbol in."""
    return frozenset(scope_context(key) for key in function_scopes(model, terminals(model)[port].function))


def _own(model: Model, function: Id[Function]) -> ScopeKey:
    item = function_item(model, function)
    if unit := item_unit(model, item):
        return unit, None
    place = item_location(model, item)
    return next(iter(printed_feeders(model, item_root(model, item))), None), place


# the sets that draw a function; of them the replicas (each conductor's lowest common unit set) and those abroad (another document)
type _Filed = tuple[tuple[ScopeKey, ...], frozenset[ScopeKey], frozenset[ScopeKey]]


@digest_cached(DIGEST_CACHE_SIZE)
def _filings(model: Model) -> frozendict[Id[Function], _Filed]:
    """Every function's `_Filed`, built once per model digest."""
    return frozendict({f: _file(model, f) for f in functions(model)})


def _file(model: Model, function: Id[Function]) -> _Filed:
    own = _own(model, function)
    printer = printing_document(model, *own)
    owners = boundary_owners(model).get(function, ())
    bounds = own[0] if own[0] in owners else next(iter(owners), None)
    terminal = function_role(model, function).terminal
    # a mate is no conductor: it makes no pin-cell replica, each side names its partner (MATE-PARTNER-REFERENCE)
    mated = {} if terminal else build_indexes(model).mates_by_port
    pairs = far_pins(model, function_ports(model, function))
    keys = [_own(model, terminals(model)[far].function) for near, far in pairs if all(f != far for _, f in mated.get(near, ()))]
    replicas = [_replica(model, function, bounds, k) for k in keys]
    reaches = terminal and printer is not None
    reached = [r or k for r, k in zip(replicas, keys, strict=True) if r or (reaches and printing_document(model, *k) == printer)]
    found = dict.fromkeys([own, *reached])
    if any(replicas) and is_rail_terminal(model, function_item(model, function)):
        del found[own]
    return tuple(found), frozenset(filter(None, replicas)), frozenset(k for k in found if printing_document(model, *k) != printer)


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

    A terminal is drawn in a set the same document prints as its own (UNIT-SCOPE), and a unit's
    boundary pin in the lowest common unit set of each conductor's two ends, whatever the document
    (UNIT-BOUNDARY-PINS, REPLICA-SET; a released unit at the design root: its place's printed field set).
    A boundary rail terminal stands in those sets only: its own unit shows the rail as a power
    symbol. A conductor into another document stays a stub.
    A far end always resolves to a port: freeze rejects a conductor whose end is not one.
    """
    return _filings(model)[function][0]


def function_replicas(model: Model, function: Id[Function]) -> frozenset[ScopeKey]:
    """The sets of `function`'s scopes that draw it as a unit boundary replica: a black box adds nothing to the page title."""
    return _filings(model)[function][1]


def prints_where(model: Model, function: Id[Function]) -> bool:
    """Whether `function` prints a where-text: a terminal, or a function drawn as a unit boundary replica."""
    return function_role(model, function).terminal or bool(function_replicas(model, function))


def function_abroad(model: Model, function: Id[Function]) -> frozenset[ScopeKey]:
    """The sets of `function`'s scopes that print in another document than its own.

    A conductor into another document stays a stub; a same-document end draws no reference.
    """
    return _filings(model)[function][2]


def inner_wires(model: Model, context: Id[Unit] | None) -> tuple[tuple[Id[Terminal], ...], ...]:
    """The drawn groups a set drawn inside `context` leaves out: a unit's inner wire, its ends in one unit and homed in other sets."""
    found = []
    for group in drawn_groups(model):
        ends = {terminals(model)[p].function for p in group}
        units = {item_unit(model, function_item(model, f)) for f in ends}
        if len(units) == 1 and None not in units and all(scope_context(_own(model, f)) != context for f in ends):
            found.append(group)
    return tuple(found)
