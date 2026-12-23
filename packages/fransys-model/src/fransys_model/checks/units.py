"""Validator: a unit's boundary."""

from typing import TYPE_CHECKING, Final

from fransys_model.derive.facts.cores import is_core
from fransys_model.derive.facts.item_of_port import item_of_port
from fransys_model.derive.facts.net_crossings import crossing_functions, earth_carried_functions, earth_net_functions, net_crossings
from fransys_model.derive.facts.net_facts import declared_nets_of
from fransys_model.derive.facts.roles import function_role
from fransys_model.derive.facts.same_pin import same_pin
from fransys_model.derive.facts.unit_crossings import (
    carried_unit,
    crossed_units,
    crosses_out_of,
    declared_owners,
    ends,
    function_gender,
    open_boundaries,
)
from fransys_model.derive.facts.unit_index import boundary_owners, boundary_unit, declared_unit, item_unit, unit_index
from fransys_model.derive.facts.unit_reach import unused_functions
from fransys_model.derive.facts.units import enclosing_boards, is_sole_unit_root
from fransys_model.derive.facts.wired_ports import wired_ports
from fransys_model.kernel import Finding, natural_join
from fransys_model.vocab.codes import finding
from fransys_model.vocab.finding_ref import ref
from fransys_model.vocab.tables import (
    boundaries,
    conductors,
    functions,
    items,
    mates,
    nodes,
    terminals,
    unused_boundaries,
    unused_ports,
)
lazy from fransys_model.kernel import findings_sorted

if TYPE_CHECKING:
    from collections.abc import Mapping

    from fransys_model.kernel import Id, Model
    from fransys_model.vocab.core import Function, Item, Terminal, Unit
    from fransys_model.vocab.units import UnusedBoundary

BOUNDARY_UNCONNECTED: Final[str] = "BOUNDARY_UNCONNECTED"
NODE_ACROSS_UNIT_BOUNDARY_OPEN: Final[str] = "NODE_ACROSS_UNIT_BOUNDARY_OPEN"
NODE_ACROSS_UNIT_BOUNDARY_JOINED: Final[str] = "NODE_ACROSS_UNIT_BOUNDARY_JOINED"
UNIT_BOUNDARY_BYPASSED: Final[str] = "UNIT_BOUNDARY_BYPASSED"
CONNECTOR_WIRED_WITHOUT_MATE: Final[str] = "CONNECTOR_WIRED_WITHOUT_MATE"
BOUNDARY_NOT_IN_UNIT: Final[str] = "BOUNDARY_NOT_IN_UNIT"
UNUSED_NOT_BOUNDARY: Final[str] = "UNUSED_NOT_BOUNDARY"
UNUSED_POINT_WIRED: Final[str] = "UNUSED_POINT_WIRED"
BOARD_SHARES_UNIT: Final[str] = "BOARD_SHARES_UNIT"
MATE_NOT_CONNECTOR: Final[str] = "MATE_NOT_CONNECTOR"
MATE_PIN_MISSING: Final[str] = "MATE_PIN_MISSING"


def _boundary_unconnected(model: Model) -> list[Finding]:
    """A net that crosses the boundary has its own finding, `NODE_ACROSS_UNIT_BOUNDARY_*`; an earth net needs none."""
    carried = crossing_functions(model) | earth_carried_functions(model)
    on_earth = earth_net_functions(model)
    found = []
    for unit, function in open_boundaries(model):
        if function in carried:
            continue
        message = f"boundary function {ref(function)} of {ref(unit)} is not connected across it and has no declared UnusedBoundary"
        if function in on_earth:
            message += "; an earth-only terminal leaves the interface with interface=False, or the parent earths it with fr.earth"
        found.append(finding(BOUNDARY_UNCONNECTED, (unit, function), message))
    return found


def _net_across_unit_boundary(model: Model) -> list[Finding]:
    """One finding per net with pins in two units that no conductor joins (layout-0322).

    `_OPEN` when a boundary pin of the net is joined across by nothing else, else `_JOINED`.
    """
    open_functions = {function for _, function in open_boundaries(model)}
    all_ports = terminals(model)
    found = []
    for net_id, held in net_crossings(model).items():
        pins = natural_join(ref(all_ports[port]) for port in held)
        net = nodes(model)[net_id]
        message = f"net {net.name or ref(net)} joins pins in different units ({pins}); a net does not cross a unit boundary"
        open_pin = any(all_ports[port].function in open_functions for port in held)
        code = NODE_ACROSS_UNIT_BOUNDARY_OPEN if open_pin else NODE_ACROSS_UNIT_BOUNDARY_JOINED
        found.append(finding(code, (net_id, *held), message))
    return found


def _unit_boundary_bypassed(model: Model) -> list[Finding]:
    boundary_of = unit_index(model).boundary_of
    found = []
    for function, item, other, record in ends(model):
        for unit in crossed_units(model, item, other):
            if function in boundary_of[unit]:
                continue
            message = f"function {ref(function)} crosses out of {ref(unit)} without being its boundary"
            subjects = (unit, function, record)
            found.append(finding(UNIT_BOUNDARY_BYPASSED, subjects, message))
    return found


def _connector_wired_without_mate(model: Model) -> list[Finding]:
    boundary_of = unit_index(model).boundary_of
    wires = conductors(model)
    cores = {c.id for c in wires.values() if is_core(model, c.id)}
    found = []
    for function, item, other, record in ends(model):
        gender = function_gender(model, function)
        if record not in wires or gender is None or record in cores:
            continue
        for unit in crossed_units(model, item, other):
            if function not in boundary_of[unit]:
                continue
            message = (
                f"a conductor lands directly on {ref(function)}, the "
                f"{gender.name.lower()} boundary connector of "
                f"{ref(unit)}; end a cable's cores at the connector's pins, or mate a plug to it: fr.mate(plug, connector)"
            )
            subjects = (unit, function, record)
            found.append(finding(CONNECTOR_WIRED_WITHOUT_MATE, subjects, message))
    return found


def _mate_not_connector(model: Model) -> list[Finding]:
    found = []
    for mate in mates(model).values():
        for end in (mate.a, mate.b):
            role = function_role(model, end)
            if not (role.terminal or role.pin_group):
                function = functions(model)[end]
                message = f"mate {ref(mate)} has end {ref(function)}, not a connector or terminal: mate two connectors"
                found.append(finding(MATE_NOT_CONNECTOR, (mate.id, end), message))
    return found


def _mate_pin_missing(model: Model) -> list[Finding]:
    """One finding per wired pin whose partner connector has no pin of its name; wired means a conductor ends on it."""
    wired = {end for c in conductors(model).values() for end in (c.a, c.b)}
    table = terminals(model)
    ports: dict[Id[Function], dict[str, Id[Terminal]]] = {}
    for port in table.values():
        ports.setdefault(port.function, {})[port.name] = port.id
    found = []
    for mate in mates(model).values():
        for here, there in ((mate.a, mate.b), (mate.b, mate.a)):
            for name, port in ports.get(here, {}).items():
                if port in wired and name not in ports.get(there, {}):
                    message = (
                        f"pin {ref(table[port])} is wired and mated, but its partner connector has no pin {name}: "
                        "mate a connector that has the pin, or remove the wire"
                    )
                    found.append(finding(MATE_PIN_MISSING, (mate.id, port), message))
    return found


def _unused_boundary_wired(
    model: Model, unused: UnusedBoundary, owners_of: Mapping[Id[Function], tuple[Id[Unit], ...]], wired: set[Id[Function]]
) -> list[Finding]:
    """One `d.unused` boundary record, a carrier's (R1761) or the unit's own `unused=`; wired across its unit is `UNUSED_POINT_WIRED`."""
    function, inner = unused.function, carried_unit(model, unused)
    owners = list(owners_of.get(function, ()))
    if not owners:
        if inner is not None:
            return [finding(UNUSED_NOT_BOUNDARY, (inner, function), f"d.unused names {ref(function)}, which is no boundary point of {ref(inner)}")]
        return (
            [finding(UNUSED_POINT_WIRED, (function,), f"d.unused names {ref(function)}, which is wired, so not unused")] if function in wired else []
        )
    if inner is not None:
        crossed = [inner] if any(crosses_out_of(model, unit, function) for unit in owners) else []
    else:
        crossed = [unit for unit in declared_owners(model, unused, owners) if crosses_out_of(model, unit, function)]
    return [
        finding(UNUSED_POINT_WIRED, (unit, function), f"d.unused names {ref(function)}, which is wired across {ref(unit)}, so not unused")
        for unit in crossed
    ]


def _wired_through_pins(model: Model, conducted: set[Id[Terminal]]) -> set[Id[Function]]:
    """The functions a wire on one of their pins contradicts (R6487).

    The pin's connector always; a function that shares the pin only when no sharing function is in use.
    """
    quiet, all_ports = unused_functions(model), terminals(model)
    found: set[Id[Function]] = set()
    for port in conducted:
        sharing = {all_ports[each].function for each in same_pin(model, port)}
        headers = {f for f in sharing if function_role(model, f).pin_group}
        found |= headers if sharing - headers - quiet else sharing
    return found


def _unused_wired(model: Model) -> list[Finding]:
    """A point or port named in `d.unused` or `unused=` that is wired is contradicted (R1762, R1766, KI-662)."""
    owners_of = boundary_owners(model)
    on_nets = {port for port in terminals(model) if declared_nets_of(model, port)}
    wired = {function for function, *_ in ends(model)} | {terminals(model)[p].function for p in on_nets}
    conducted = {end for c in conductors(model).values() for end in (c.a, c.b)} | on_nets  # a join or a mate is no wire
    wired |= _wired_through_pins(model, conducted)
    used = wired_ports(model) | on_nets | {each for port in conducted for each in same_pin(model, port)}
    found = [f for unused in unused_boundaries(model).values() for f in _unused_boundary_wired(model, unused, owners_of, wired)]
    found += [
        finding(UNUSED_POINT_WIRED, (record.port,), f"d.unused names {ref(terminals(model)[record.port])}, which is wired, so not unused")
        for record in unused_ports(model).values()
        if record.port in used
    ]
    return found


def _boundary_membership(model: Model) -> list[Finding]:
    subtree_of = unit_index(model).subtree_of
    found = []
    for record in boundaries(model).values():
        function = functions(model)[record.function]
        unit = boundary_unit(model, record.id)
        if declared_unit(items(model)[function.item]) not in subtree_of[unit]:
            message = f"boundary function {ref(function)}'s item does not belong to {ref(unit)}'s subtree"
            found.append(finding(BOUNDARY_NOT_IN_UNIT, (unit, record.function), message))
    return found


def _board_shares_unit(model: Model) -> list[Finding]:
    """A board that shares its unit and has a pin wired inside needs a unit document of its own (R2481, R2484, R2511).

    A shared board with no pin wired inside stays legal (a declared net has no public spelling); `unit=None` is its own unit (R2496).
    """
    used: set[Id[Item]] = set()
    for conductor in conductors(model).values():
        for port in (conductor.a, conductor.b):
            inside = enclosing_boards(model, item_of_port(model, port))[-1:]
            if inside and not is_sole_unit_root(model, inside[0]) and not function_role(model, terminals(model)[port].function).pin_group:
                used.add(inside[0])
    return [
        finding(BOARD_SHARES_UNIT, (item.id,), f"board {ref(item)} shares its unit with another top-level device; give it a unit of its own")
        for item in items(model).values()
        if item.id in used and item_unit(model, item.id) is not None
    ]


def check_units(model: Model) -> tuple[Finding, ...]:
    """Check every unit's boundary.

    `ERROR`: `BOUNDARY_UNCONNECTED`, `UNIT_BOUNDARY_BYPASSED`, `BOUNDARY_NOT_IN_UNIT`, `MATE_NOT_CONNECTOR`, `MATE_PIN_MISSING`,
    `UNUSED_NOT_BOUNDARY`, `UNUSED_POINT_WIRED`, `BOARD_SHARES_UNIT`; the others `WARNING`. Sorted by code.
    """
    return findings_sorted(
        [
            *_boundary_unconnected(model),
            *_net_across_unit_boundary(model),
            *_unit_boundary_bypassed(model),
            *_connector_wired_without_mate(model),
            *_mate_not_connector(model),
            *_mate_pin_missing(model),
            *_unused_wired(model),
            *_boundary_membership(model),
            *_board_shares_unit(model),
        ]
    )
