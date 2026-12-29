"""The core `Anchor` of each stand pin: its power symbol's turn, origin and outline per pin side.

Read once from the symdef layer (SB11); the core moves the values and knows no power kind.
"""

from typing import TYPE_CHECKING, cast

from electrical_symbols import WIRING_GRID, marking_slot, power_symbol_key
from fransys_layout import Direction
from fransys_layout.core import Anchor, Box, PinRef, Pose, Side
from fransys_layout.symbols import library_symbol, measured_slots, side_direction, turned_view
from fransys_model.derive import port_power_text, stands_among
from fransys_model.derive.order import functions_in_order
from fransys_model.layout import Orientation

from .placement_ids import symbol_key
from .placement_kit import refuse

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping

    from electrical_symbols import Library
    from fransys_model.kernel import Id, Model
    from fransys_model.vocab import Function, Terminal

    from .placement_kit import SymbolKit

__all__ = ["anchors_of", "stand_extents", "stood"]

_TURNS = tuple(Orientation)[:4]
# (quarter turns round the pin side, reach in steps): straight out first, then along the owner;
# the deeper straight-out reaches stagger close pins; the deepest stands last (LADDER-OPEN steps on from it)
_APPROACHES = (
    (0, 1),
    (0, 2),
    (1, 1),
    (3, 1),
    (1, 2),
    (3, 2),
    (1, 3),
    (3, 3),
    (0, 3),
    (0, 4),
    (0, 5),
    (0, 6),
)
_AROUND = tuple(Direction)  # clockwise from N, so two on is the opposite


def stood(model: Model, kit: SymbolKit) -> Iterator[tuple[str, str, Id[Terminal], str]]:
    """(symbol id, pin name, port, `PowerKind` value) of each pick port on a power net."""
    for function in cast("tuple[Id[Function], ...]", functions_in_order(model, kit)):
        pick = kit[function]
        power = stands_among(model, pick.ports)
        for port in cast("tuple[Id[Terminal], ...]", functions_in_order(model, pick.ports)):
            if port in power:  # the pins of one symbol in model port-name order, so the fit never depends on the Id salt
                yield symbol_key(model, function), pick.ports[port], port, power[port].value


def _first_port(library: Library, key: str) -> str:
    """The id of `key`'s first port in name order: a power symbol has one."""
    return min(port.id for port in library_symbol(library, key).ports)


def _pins(library: Library, key: str) -> dict[Orientation, tuple[Side, int, int]]:
    """The first port of `key` at each turn: the side it faces and its offset."""
    symbol = library_symbol(library, key)
    first = (_first_port(library, key),)
    pins = {turn: turned_view(symbol, library, turn.name, first).pins[0] for turn in _TURNS}
    return {turn: (pin.side, pin.dx, pin.dy) for turn, pin in pins.items()}


def _pose(
    key: str, side: Direction, quarter: int, reach: int, at: tuple[Mapping[Orientation, Box], Mapping[Orientation, tuple[Side, int, int]]]
) -> Pose:
    """The turn of `key` whose port faces a pin `reach` steps off, `quarter` turns round `side`.

    Its box is `keeps` at that turn: the keep-out with the rail's text measured into its slot.
    """
    out = _AROUND[(_AROUND.index(side) + quarter) % len(_AROUND)]
    back = _AROUND[(_AROUND.index(out) + 2) % len(_AROUND)]
    keeps, pins = at
    for turn, (facing, px, py) in pins.items():
        if side_direction(facing) is back:
            sx, sy = out.value
            dx, dy = sx * reach * WIRING_GRID - px, sy * reach * WIRING_GRID - py
            b = keeps[turn]
            box = Box(b.x + dx, b.y + dy, b.w, b.h)
            return Pose(turn.name, (dx, dy), box, (sx * reach * WIRING_GRID, sy * reach * WIRING_GRID))
    msg = f"symbol {key!r} has no turn whose port faces {back.name}; use a one-port symbol"
    return refuse(f"symbol {key}", msg)


def _keeps(model: Model, key: str, port: Id[Terminal], library: Library, height: int) -> dict[Orientation, Box]:
    """The keep-out of `key` at each turn, the text of `port` measured into its slot (TEXT-BOX-MEASURED); `height` is the text height in G."""
    text = port_power_text(model, port)
    symbol = library_symbol(library, key)
    found = {}
    for turn in _TURNS:
        slot = marking_slot(_first_port(library, key))
        found[turn] = measured_slots(symbol, turn.name, {slot: text} if text else {}, library, height)[1]
    return found


def stand_extents(
    model: Model, ports: Mapping[Id[Terminal], str], sides: Mapping[str, str], library: Library, height: int
) -> dict[str, tuple[int, int]]:
    """How far the name of the power symbol straight out of each n or s pin takes its box left and right of the pin, in G.

    A side the name does not widen takes none. `ports` is each port to its pin name, `sides` each pin name's box side;
    a mating port stands across the body.
    """
    power = stands_among(model, ports)
    found: dict[str, tuple[int, int]] = {}
    for port, name in ports.items():
        pin = name.removesuffix(".mate")
        if port not in power or sides.get(pin) not in ("n", "s"):
            continue
        out = Direction.N if (sides[pin] == "n") == (pin == name) else Direction.S
        key = power_symbol_key(power[port].value)
        at = (_keeps(model, key, port, library, height), _pins(library, key))
        pose = _pose(key, out, 0, 1, at)
        box, named = pose.outline, at[0][Orientation[pose.turn]]
        bare = measured_slots(library_symbol(library, key), pose.turn, {}, library, height)[1]
        left, right = found.get(pin, (0, 0))
        found[pin] = max(left, -box.x if named.x < bare.x else 0), max(right, box.x + box.w if named.x + named.w > bare.x + bare.w else 0)
    return found


def anchors_of(model: Model, kit: SymbolKit, library: Library, height: int) -> tuple[Anchor, ...]:
    """One `Anchor` per stand pin, in kit order; `height` is the text height in G."""
    found = []
    for sym_id, name, port, kind in stood(model, kit):
        key = power_symbol_key(kind)
        at = (_keeps(model, key, port, library, height), _pins(library, key))
        poses = tuple((side.name, _pose(key, side, q, r, at)) for side in Direction for q, r in _APPROACHES)
        found.append(Anchor(PinRef(sym_id, name), poses))
    return tuple(found)
