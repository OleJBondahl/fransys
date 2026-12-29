"""The picks of a connector drawn as single pins (`derive.connector_view`): one contact per shown pin, keyed by its port."""

from typing import TYPE_CHECKING

from electrical_symbols import is_mating_port
from fransys_layout.symbols import library_symbol
from fransys_model.derive import connected_ports, mate_pairs, port_name

from .kit_keys import box_ports
from .placement_kit import Pick, refuse
from .symbol_bind import Shape, Target, port_of

if TYPE_CHECKING:
    from collections.abc import Mapping

    from electrical_symbols import Library
    from fransys_model.kernel import Id, Model
    from fransys_model.vocab import Function, Terminal

__all__ = ["pin_picks", "shown_ports"]


def _pick(model: Model, library: Library, port: Id[Terminal], choice: tuple[str | None, frozendict[str, str]]) -> Pick:
    """The contact of one pin: its port bound to the symbol's wire port, or the port map's."""
    (symbol, port_map), name = choice, port_name(model, port)
    ports = {p.id for p in library_symbol(library, symbol, 1).ports if not is_mating_port(p.id)} if symbol else set()
    chosen = port_of(name, Shape(1, (), {}), port_map, Target(ports, {}, 1))
    if symbol is None or chosen is None or chosen not in ports:
        refuse(f"connector pin {name}", f"no port of symbol {symbol} to bind it to: draw the connector as a box")
    return Pick(symbol, 1, frozendict({port: chosen}))


def shown_ports(model: Model) -> frozenset[Id[Terminal]]:
    """The ports a single pin is drawn for: wired, or mated (its partner reference stands at it)."""
    return connected_ports(model) | {p for _, a, b in mate_pairs(model) for p in (a, b)}


def pin_picks(model: Model, library: Library, choices: Mapping[Id[Function], tuple[str | None, frozendict[str, str]]]) -> dict[Id[Terminal], Pick]:
    """One pick per shown pin of each connector in `choices`, by its port."""
    shown = shown_ports(model)
    return {p: _pick(model, library, p, choice) for f, choice in choices.items() for p in box_ports(model, f) if p in shown}
