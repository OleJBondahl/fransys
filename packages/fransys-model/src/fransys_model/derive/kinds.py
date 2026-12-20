"""The named facts the overview colours and filters by: an item's kind, a signal's kind.

Reached as `derive.item_kind` and `derive.signal_kind` (model-0197). Both read facts that
already have one home and decide nothing a second time.
"""

from dataclasses import replace
lazy from collections.abc import Callable

from fransys_model.derive.facts.item_predicates import is_cable, terminal_items
from fransys_model.derive.facts.junctions import junction_pins
from fransys_model.derive.facts.unit_index import require, unit_index
from fransys_model.derive.facts.units import external, is_harness
from fransys_model.elecdef import Signal
from fransys_model.vocab.enums import ItemKind
from fransys_model.vocab.roles import ITEM_ROLES
from fransys_model.vocab.tables import items
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab.core import Item
lazy from fransys_model.vocab.roles_types import ItemRole

from .facts.children import child_items
from .facts.plc_wiring import is_digital_out
from .facts.roles import function_role
from .indexes import build_indexes
from .lookups import strip_set
from .plc_rack import is_plc_module
from .rows_plc import SignalKind

__all__ = ["cdp_kind", "item_kind", "item_role", "signal_kind"]

_SIGNAL_KINDS = {
    signal: SignalKind.DIGITAL_OUT
    if is_digital_out(signal)
    else SignalKind(f"{'analogue' if signal.analogue else 'digital'}_{'out' if signal.output else 'in'}")
    for signal in Signal
}


def signal_kind(signal: Signal) -> SignalKind:
    """The form and direction of a PLC signal type, for a channel's facet or a field request's.

    `DI` is digital in, `DO` and `RELAY` digital out; the two analogue inputs and `RTD` analogue in;
    the two analogue outputs analogue out. A channel and the request it serves give one kind.
    """
    return _SIGNAL_KINDS[signal]


def _only_connectors(model: Model, item: Id[Item]) -> bool:
    """Whether `item` has functions and every one is a `CONNECTOR` (as `box_lines` reads it)."""
    held = build_indexes(model).functions_by_item.get(item, ())
    return bool(held) and all(function_role(model, f).pin_group for f in held)


# The first test that holds names the kind: a harness wins over its cable, a board over its plugs.
_TESTS: tuple[tuple[ItemKind, Callable[[Model, Item], bool]], ...] = (
    (ItemKind.HARNESS, lambda model, item: is_harness(model, item.id)),
    (ItemKind.CABLE, lambda model, item: is_cable(model, item.id)),
    (ItemKind.TERMINAL, lambda model, item: item.id in terminal_items(model)),
    (ItemKind.STRIP, lambda model, item: item.id in strip_set(model)),
    (ItemKind.PLC_MODULE, is_plc_module),
    (ItemKind.BOARD, lambda model, item: item.part in unit_index(model).pcb_parts),
    (ItemKind.JUNCTION, lambda model, item: item.id in junction_pins(model)),
    (ItemKind.CONNECTOR, lambda model, item: _only_connectors(model, item.id)),
)


def item_kind(model: Model, item: Id[Item]) -> ItemKind:
    """What `item` is: harness, cable, terminal, strip, PLC module, board, junction, connector or device.

    The first that holds, in that order. Each test is the one predicate that already decides it:
    `is_harness`, `is_cable`, `terminal_items`, `strip_set`, `is_plc_module`, a part with a `pcb`
    facet, a `Junction` record, and an item whose functions are all connectors. `DEVICE` is the rest.

    Raises:
        SchemaError: `item` is not an item of `model`.
    """
    record = require(items(model).get(item), "item", item)
    return next((kind for kind, test in _TESTS if test(model, record)), ItemKind.DEVICE)


def item_role(model: Model, item: Id[Item]) -> ItemRole:
    """The role of `item`: its `item_kind` row plus the rack, external, root flags.

    Lives beside `item_kind` so `facts/roles` never imports it back.
    """
    role = ITEM_ROLES[item_kind(model, item)]
    rack = any(is_plc_module(model, items(model)[c]) for c in child_items(model, item))
    root = any(item in roots for roots in unit_index(model).own_roots.values())
    return replace(
        role,
        rack=rack,
        external=external(model, item),
        unit_root=root,
    )


def cdp_kind(signal: Signal) -> str:
    """The CDP kind of a signal type: `DI`, `DO`, `AI` or `AO`; a Pt100 is `AI`, a relay output `DO`."""
    form, _, direction = signal_kind(signal).name.partition("_")
    return form[0] + direction[0]
