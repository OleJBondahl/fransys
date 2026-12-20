"""The one-pole contacts drawn as one multi-pole symbol, with their lead and each port's pole.

A gang is the one-pole contacts of one actuator group (`actuated_group`) or of one device
(`owned_contacts`) that join the poles of one multi-pole function, one contact per pole
(ACTUATOR-PLACEMENT, R4745, R4868). Contacts of two circuits never share a neighbour's poles.
"""

from collections import defaultdict
from typing import TYPE_CHECKING, cast

from fransys_model.derive.actuated import actuated_group
from fransys_model.derive.contacts import owned_contacts
from fransys_model.derive.designation_label import designation_holder
from fransys_model.derive.facts.closure import net_of
from fransys_model.derive.facts.part_poles import pole_count
from fransys_model.derive.facts.roles import function_role
from fransys_model.derive.indexes import build_indexes
from fransys_model.derive.order import functions_in_order
from fransys_model.derive.pole_lists import function_poles
from fransys_model.derive.rows_pole_gangs import PoleGang, PolePort
from fransys_model.kernel import DIGEST_CACHE_SIZE, Id, Model, digest_cached
from fransys_model.vocab.tables import functions, terminals
lazy from fransys_model.vocab.core import Function, Terminal

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

__all__ = ["pole_gangs"]

_MIN_PORTS = 4  # two poles with no shared pin
_MIN_POLES = 2


@digest_cached(DIGEST_CACHE_SIZE)
def _pole_of_port(model: Model) -> Mapping[Id[Terminal], tuple[Id[Function], int]]:
    """Each port of a multi-pole function with the function and the pole it is on."""
    by_function = build_indexes(model).ports_by_function
    found: dict[Id[Terminal], tuple[Id[Function], int]] = {}
    for function in functions(model).values():
        own = by_function.get(function.id, ())
        poles = function_poles(model, function) if len(own) >= _MIN_PORTS else ()
        if pole_count(poles) < _MIN_POLES or pole_count(poles) != len(poles):  # a multi-pole function with no shared pin
            continue
        number = {end.id: k for k, pole in enumerate(poles) for end in pole.ends}
        found.update({p: (function.id, number[t]) for p in own if (t := terminals(model)[p].template) in number})
    return found


def _joined_poles(model: Model, function: Id[Function]) -> dict[Id[Function], set[int]]:
    """The multi-pole functions `function` joins by nets, each with the poles it joins."""
    poles = _pole_of_port(model)
    found: dict[Id[Function], set[int]] = defaultdict(set)
    for port in build_indexes(model).ports_by_function.get(function, ()):
        net = net_of(model, port)
        for other in net.ports if net else ():
            if hit := poles.get(other):
                found[hit[0]].add(hit[1])
    return found


def _in_order(model: Model, keys: Iterable[Id[Function]]) -> tuple[Id[Function], ...]:
    """`keys`, functions only, in the model's function order."""
    return cast("tuple[Id[Function], ...]", functions_in_order(model, keys))


def _one_pole_contacts(model: Model, drawn: Iterable[Id[Function]]) -> tuple[Id[Function], ...]:
    """The drawn one-pole contact functions in order."""
    table = functions(model)
    mine = (f for f in drawn if function_role(model, f).contact and pole_count(function_poles(model, table[f])) == 1)
    return _in_order(model, mine)


def _groups(model: Model, contacts: Iterable[Id[Function]]) -> list[dict[object, list[Id[Function]]]]:
    """The fact-B groups of `contacts`, each split by function role: the actuator's and the device's."""
    table, found = functions(model), {}
    for f in contacts:
        for group in (actuated_group(model, f), owned_contacts(model, designation_holder(model, table[f].item))):
            found.setdefault(group, None)
    wanted = set(contacts)
    split: list[dict[object, list[Id[Function]]]] = []
    for group in found:
        by_kind: dict[object, list[Id[Function]]] = defaultdict(list)
        for f in group:
            if f in wanted:
                by_kind[function_role(model, f)].append(f)
        split.append(by_kind)
    return split


def _neighbour_gangs(model: Model, members: list[Id[Function]], claimed: set[Id[Function]]) -> list[list[Id[Function]]]:
    """The members that join distinct poles of one neighbour, one each, in the neighbour's pole order."""
    joins = {m: _joined_poles(model, m) for m in members}
    found = []
    for neighbour in _in_order(model, {n for j in joins.values() for n in j}):
        at: dict[int, list[Id[Function]]] = defaultdict(list)
        for m in members:
            if m not in claimed and len(joins[m].get(neighbour, ())) == 1:
                at[next(iter(joins[m][neighbour]))].append(m)
        picked = [at[k][0] for k in range(max(at, default=-1) + 1) if len(at.get(k, ())) == 1]
        if len(picked) >= _MIN_POLES:
            claimed.update(picked)
            found.append(picked)
    return found


def _gang(model: Model, members: list[Id[Function]]) -> PoleGang:
    """The row of `members`: the first leads and member k's ports are pole k."""
    own = build_indexes(model).ports_by_function
    pole_of = tuple(PolePort(port=p, pole=k) for k, m in enumerate(members) for p in own.get(m, ()))
    return PoleGang(lead=members[0], members=tuple(members), poles=len(members), pole_of=pole_of)


def pole_gangs(model: Model, drawn: frozenset[Id[Function]]) -> tuple[PoleGang, ...]:
    """One `PoleGang` per set of drawn one-pole contacts that join the poles of one multi-pole function.

    The contacts come from one fact-B group (`actuated_group` or `owned_contacts`) and have one
    function kind; each joins a distinct pole of the neighbour, and its order is the neighbour's.
    The first member leads. Two contacts on one pole, or on two poles, make no gang.
    """
    claimed: set[Id[Function]] = set()
    rows = {}
    for by_kind in _groups(model, _one_pole_contacts(model, drawn)):
        for members in by_kind.values():
            for picked in _neighbour_gangs(model, members, claimed):
                rows[picked[0]] = _gang(model, picked)
    return tuple(rows[lead] for lead in _in_order(model, rows))
