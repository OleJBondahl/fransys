"""The ordering ladder (ORDER-LADDER OL1): the one key for every sequence no stricter rule orders.

L0 is 0 for a thing that has a designation, else 1. L1 is its printed designation, natural; a part of
a thing (pin, port, terminal, function) uses its holder's. L2 is the thing's own short printed text, natural.
L3 is the authoring key, natural part by part. No rung reads an `Id`.
"""

from typing import Any
lazy from collections.abc import Callable, Iterable

from fransys_model.derive.designation import item_designation, port_marking
from fransys_model.derive.designation_label import terminal_of
from fransys_model.derive.facts.item_of_port import item_of_port
from fransys_model.derive.facts.net_facts import net_potential
from fransys_model.derive.facts.subjects import subject_kind_text
from fransys_model.derive.indexes import build_indexes
from fransys_model.derive.lookups import terminal_strip
from fransys_model.derive.order_groups import authoring_rung
from fransys_model.kernel import DIGEST_CACHE_SIZE, AuthoringKey, Id, Model, NaturalKey, SchemaError, digest_cached, natural_key
from fransys_model.vocab.tables import conductors, functions, items, nodes, terminals
lazy from fransys_model.vocab.connectivity import Conductor, Node, RailGroup
lazy from fransys_model.vocab.core import Function, Item, Terminal

__all__ = ["LadderKey", "designation_key", "function_order_text", "ladder_key", "pin_rungs", "rail_groups_in_order"]

type LadderKey = tuple[int, NaturalKey, tuple[Any, ...], tuple[Any, ...]]
type _Subject = Id[Item] | Id[Terminal] | Id[Function] | Id[Node] | Id[Conductor]

_NONE = natural_key("")


def designation_key(model: Model, item: Id[Item]) -> NaturalKey:
    """`natural_key` of `item`'s printed designation: the one spelling of "by designation" (L1)."""
    return natural_key(item_designation(model, item))


def pin_rungs(marking: str, key: AuthoringKey) -> tuple[tuple[NaturalKey], tuple[Any, ...]]:
    """L2 and L3 of a pin: its marking in natural order (`2` before `10`, `A1` after), then its authoring key."""
    return (natural_key(marking),), authoring_rung(key)


def _held(model: Model, item: Id[Item]) -> tuple[int, NaturalKey]:
    """L0 and L1 of `item`: its printed designation, or an undesignated 1 and the empty text (the ladder never raises)."""
    try:
        return 0, designation_key(model, item)
    except SchemaError:  # an item with no designation yet: the numbering finding names it
        return 1, _NONE


def _item_rungs(model: Model, item: Id[Item]) -> LadderKey:
    record = items(model)[item]
    strip, terminal = terminal_strip(model, item), terminal_of(model, item)
    if strip is not None and terminal is not None:
        return (*_held(model, strip), (natural_key(terminal.group), terminal.index), authoring_rung(record.key))
    return (*_held(model, item), (), authoring_rung(record.key))


def _port_rungs(model: Model, port: Id[Terminal]) -> LadderKey:
    record = terminals(model)[port]
    l2, l3 = pin_rungs(port_marking(model, port), record.key)
    l0, l1, terminal_rung, _ = _item_rungs(model, item_of_port(model, port))
    return (l0, l1, (*terminal_rung, *l2), l3)


def _least_marking(model: Model, function: Id[Function]) -> str:
    """A function's least pin marking in natural order, or its name where no pin is marked (R4309)."""
    markings = (port_marking(model, port) for port in build_indexes(model).ports_by_function.get(function, ()))
    return min(markings, key=natural_key, default=functions(model)[function].name)


def _function_rungs(model: Model, function: Id[Function]) -> LadderKey:
    """A function's L2 is its least pin marking: a contact's `13` before a coil's `A1`, no contact rank."""
    record = functions(model)[function]
    return (*_held(model, record.item), (natural_key(_least_marking(model, function)),), authoring_rung(record.key))


def function_order_text(model: Model, function: Id[Function]) -> str:
    """A function's `ladder_key` rungs as text: printed designation, least pin marking, authoring key; never an Id."""
    record = functions(model)[function]
    return f"{item_designation(model, record.item)} {_least_marking(model, function)} {'/'.join(record.key)}"


def _net_rungs(model: Model, net: Id[Node]) -> LadderKey:
    """Every net prints a name, so no net is undesignated: its L2 is that name, named and unnamed interleaved (D1)."""
    record = nodes(model)[net]
    text = record.name or net_potential(model, net) or "/".join(record.key)
    return 0, _NONE, (natural_key(text),), authoring_rung(record.key)


def _conductor_rungs(model: Model, conductor: Id[Conductor]) -> LadderKey:
    return 1, _NONE, (), authoring_rung(conductors(model)[conductor].key)


_RUNGS: dict[str, Callable[[Model, Any], LadderKey]] = {
    "port": _port_rungs,
    "function": _function_rungs,
    "net": _net_rungs,
    "conductor": _conductor_rungs,
    "item": _item_rungs,
}


@digest_cached(DIGEST_CACHE_SIZE)
def _ladder_keys(_model: Model) -> dict[Any, LadderKey]:
    """The ladder keys read so far, filled by `ladder_key` with pure results of this model."""
    return {}


def rail_groups_in_order(model: Model, groups: Iterable[RailGroup]) -> list[RailGroup]:
    """The declared rail groups by their first terminal's ladder key."""
    return sorted(groups, key=lambda group: ladder_key(model, group.terminals[0]))


def ladder_key(model: Model, subject: _Subject) -> LadderKey:
    """The order of any model thing no stricter rule orders: (L0, L1, L2, L3), total and free of `Id` values.

    Dispatches on the subject's kind; a kind outside item, port, function, net and conductor raises `SchemaError`.
    """
    memo = _ladder_keys(model)
    if subject in memo:
        return memo[subject]
    kind = subject_kind_text(subject)
    if kind not in _RUNGS:
        msg = f"ladder_key orders items, ports, functions, nets and conductors, not a {kind}"
        raise SchemaError(msg, kind="ladder_key")
    return memo.setdefault(subject, _RUNGS[kind](model, subject))
