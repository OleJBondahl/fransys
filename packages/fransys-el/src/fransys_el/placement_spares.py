"""A spare terminal: a terminal none of whose nets has a second end (R356, LEFT-OUT-LISTED)."""

from typing import TYPE_CHECKING

from fransys_model.derive import drawn_physical_nets, function_item, is_earthed_or_hidden, terminal_items

from .kit_keys import function_of
from .placement_skips import SPARE_TERMINAL

if TYPE_CHECKING:
    from fransys_layout.core import PinRef
    from fransys_model.kernel import Id, Model
    from fransys_model.vocab import Terminal

    from .placement_kit import PickKey, SymbolKit

__all__ = ["earthed_or_hidden_symbols", "spare_leads"]


def earthed_or_hidden_symbols(model: Model, pins: frozendict[Id[Terminal], PinRef]) -> frozenset[str]:
    """The symbols with a pin `d.earth` lists or whose wire `hide_pe` leaves out: connected though not drawn so (R5044, R5046)."""
    return frozenset(pin.sym for port, pin in pins.items() if is_earthed_or_hidden(model, port))


def spare_leads(
    model: Model,
    kit: SymbolKit,
    ids: frozendict[PickKey, str],
    pins: frozendict[Id[Terminal], PinRef],
    connected: frozenset[str],
) -> frozendict[PickKey, str]:
    """Each kit key left off the page, with its reason (R356, R364).

    A terminal whose every net ends on it alone, and not in `connected`, is a spare terminal. A function on no net is
    unwired, or a spare function when `derive.carried_functions` names it (an unwired contact).
    """
    met = _wired_symbols(model, pins) | connected
    terminals = terminal_items(model)
    out: dict[PickKey, str] = {}
    for key, pick in kit.items():
        item = function_item(model, function_of(model, key))
        if not pick.members and ids[key] not in met and item in terminals:
            out[key] = SPARE_TERMINAL
    return frozendict(out)


def _wired_symbols(model: Model, pins: frozendict[Id[Terminal], PinRef]) -> frozenset[str]:
    """The symbols a drawn wire reaches past."""
    met: set[str] = set()  # a symbol with a net that reaches past it
    for ports in (net.ports for net in drawn_physical_nets(model)):  # a bridge is no wire (R705)
        ends = {pins[p].sym if p in pins else None for p in ports}  # None: not drawn
        if len(ends) > 1:
            for sym in filter(None, ends):
                met.add(sym)
    return frozenset(met)
