"""The ports the schematic engine counts as connected: `wired` of its read step, as a fact.

A port is connected when a kept connection or net group ends on it, a connection or group with an
undrawn far end strands it, or it is a rail end (model-0325, amended). It is not `port_is_reached`.
"""

from fransys_model.derive.facts.item_of_port import item_of_port
from fransys_model.derive.facts.item_predicates import terminal_items
from fransys_model.derive.facts.roles import function_role
from fransys_model.derive.facts.units import (
    boundary,
    crosses_unit,
    units,
)
from fransys_model.derive.power import drawn_conductors, is_rail_terminal, port_power_kind
from fransys_model.derive.structure import schematic_functions
from fransys_model.kernel import DIGEST_CACHE_SIZE, Id, Model, digest_cached
from fransys_model.vocab.enums import PowerKind
from fransys_model.vocab.tables import conductors, functions, nodes, terminals
lazy from fransys_model.vocab.connectivity import Conductor
lazy from fransys_model.vocab.core import Function, Terminal

__all__ = ["boundary_rail_wires", "connected_ports"]


def _undrawn(model: Model, drawn: frozenset[Id[Function]]) -> frozenset[Id[Function]]:
    """The rail terminals of `drawn`: their wires become rail ends."""
    table = functions(model)
    return frozenset(f for f in drawn if function_role(model, f).terminal and is_rail_terminal(model, table[f].item))


def _live(model: Model, port: Id[Terminal]) -> bool:
    return port_power_kind(model, port) is not PowerKind.NONE


def _rail_ends(model: Model, conductor: Conductor, sets: tuple[frozenset[Id[Function]], frozenset[Id[Function]]]) -> frozenset[Id[Terminal]] | None:
    """The drawn ends of a rail wire, `None` when the conductor is no rail wire."""
    specs, undrawn = sets
    strips = terminal_items(model)
    ends = (conductor.a, conductor.b)
    function = [terminals(model)[p].function for p in ends]
    pins = {f for f in specs if functions(model)[f].item not in strips}
    if not any(f in undrawn for f in function):
        is_wire = all(f in pins and _live(model, p) for f, p in zip(function, ends, strict=True))
    else:
        is_wire = any(f in specs - undrawn and _live(model, p) for f, p in zip(function, ends, strict=True))
    if not is_wire:
        return None
    keep = specs - undrawn if any(f in undrawn for f in function) else pins
    return frozenset(p for f, p in zip(function, ends, strict=True) if f in keep)


def _wires(model: Model) -> tuple[Conductor, ...]:
    """The conductors a drawing connects: no bridge and no rail bond (`drawn_conductors`)."""
    drawn = drawn_conductors(model)
    return tuple(c for c in conductors(model).values() if c.id in drawn)


def _stand_ends(model: Model, specs: frozenset[Id[Function]]) -> frozenset[Id[Terminal]]:
    """The pins of drawn parts that stand their potential's symbol: each is connected by its stand."""
    strips, table = terminal_items(model), functions(model)
    return frozenset(
        p for p, record in terminals(model).items() if record.function in specs and table[record.function].item not in strips and _live(model, p)
    )


def _split(model: Model, sets: tuple[frozenset[Id[Function]], frozenset[Id[Function]]]) -> tuple[set[Id[Terminal]], list[Conductor]]:
    """The rail ends (rail wires and stands) and the conductors left as connections."""
    rail: set[Id[Terminal]] = set()
    kept: list[Conductor] = []
    for conductor in _wires(model):
        found = None if conductor.id in boundary_rail_wires(model) else _rail_ends(model, conductor, sets)
        if found is None:
            kept.append(conductor)
        else:
            rail |= found
    return rail | _stand_ends(model, sets[0]), kept


def _group_ends(model: Model, undrawn: frozenset[Id[Function]], rail: set[Id[Terminal]]) -> set[Id[Terminal]]:
    """The kept net groups' ports, less removed rail terminals and rail ends."""
    found: set[Id[Terminal]] = set()
    for net in nodes(model).values():
        left = [p for p in net.ports if terminals(model)[p].function not in undrawn and p not in rail]
        whole = len(left) == len(net.ports)
        held = list(net.ports) if whole else left
        if whole or len(held) > 1:
            found |= set(held)
    return found


def _sets(model: Model) -> tuple[tuple[frozenset[Id[Function]], frozenset[Id[Function]]], frozenset[Id[Function]], frozenset[Id[Function]]]:
    """The drawn and the undrawn functions of the rail rule, and the undrawn ones on a unit's boundary."""
    drawn = frozenset(schematic_functions(model))
    undrawn = _undrawn(model, drawn)
    edge = frozenset(f for unit in units(model) for f in boundary(model, unit))
    return (drawn - (undrawn - edge), undrawn), undrawn, undrawn & edge


@digest_cached(DIGEST_CACHE_SIZE)
def boundary_rail_wires(model: Model) -> frozenset[Id[Conductor]]:
    """The wires from a live pin across a unit boundary to a rail terminal on it: drawn with the terminal (UNIT-BOUNDARY-PINS).

    Any other rail terminal draws no symbol, so its wires are rail ends, not connections.
    """
    sets, _, edge = _sets(model)
    return frozenset(
        c.id
        for c in _wires(model)
        if any(terminals(model)[p].function in edge for p in (c.a, c.b))
        and crosses_unit(model, *(item_of_port(model, p) for p in (c.a, c.b)))
        and _rail_ends(model, c, sets) is not None
    )


@digest_cached(DIGEST_CACHE_SIZE)
def connected_ports(model: Model) -> frozenset[Id[Terminal]]:
    """Every port a kept connection or net group ends on, a stranded end, or a rail end.

    A net group loses the ports of removed rail terminals and rail ends first.
    """
    sets, undrawn, _ = _sets(model)
    rail, kept = _split(model, sets)
    wired = {p for c in kept for p in (c.a, c.b)}
    return frozenset(rail | wired | _group_ends(model, undrawn, rail))
