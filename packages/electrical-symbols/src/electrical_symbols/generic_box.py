"""The labelled-box placeholder for a function with no matching symbol rule or choice.

A real toolkit symbol, not a consumer's private struct (decision layout-0042).
"""

import math
from dataclasses import replace
from itertools import zip_longest
from typing import TYPE_CHECKING

from symdef import Direction, Point, Polyline, Port, Reference, Slot, Status, Symbol, SymbolKind, pole_port, repeat

from electrical_symbols.box_ports import (
    BOX_BODY,
    BOX_FRAME,
    BOX_POLE,
    BOX_PORTS,
    EAST,
    G_PER_MODULE,
    GENERIC_BOX_KEY,
    NORTH,
    PORT_PITCH,
    SOUTH,
    WEST,
    default_sides,
    marking_slot,
)
from electrical_symbols.errors import SymbolsError

if TYPE_CHECKING:
    from collections.abc import Mapping

_DIRECTION = {NORTH: Direction.N, SOUTH: Direction.S, EAST: Direction.E, WEST: Direction.W}
_SIDE_SIDES = (EAST, WEST)

# Geometry, in module units (M, DESIGN 6.1), read from the frame symbol's data (generic-box-frame.toml):
# a port every PORT_PITCH, the minimum body and the `tag` slot beside it.
_SLOTS = {slot.id: slot for slot in BOX_FRAME.slots}
_TAG = _SLOTS["tag"]
_BODY_HEIGHT = float(BOX_BODY.max.y - BOX_BODY.min.y)
_MIN_BODY_WIDTH = float(BOX_BODY.max.x - BOX_BODY.min.x)
_TAG_WIDTH, _TAG_HEIGHT = map(float, _TAG.box)
_TAG_GAP = float(_TAG.position.x - BOX_BODY.max.x)
# A flat marking is E of its wire, just inside the body edge; a turned one stands beside its wire (1 M wide) and
# starts just inside the edge: each is the offset of a marking slot from its port in the frame.
_FLAT, _TURNED = _SLOTS[marking_slot("a")], _SLOTS[marking_slot("b")]
_MARK_OFFSET_X = float(_FLAT.position.x - BOX_PORTS["a"].position.x)
_MARK_OFFSET_Y = float(_FLAT.position.y - BOX_PORTS["a"].position.y)
_MARK_TURN_X = float(_TURNED.position.x - BOX_PORTS["b"].position.x)
_MARK_TURN_EDGE = float(_TURNED.position.y - BOX_PORTS["b"].position.y)
# Clearance, in tag heights, that holds adjacent-side markings one text height apart (R4194)
_SIDE_CLEARANCE_TAGS = 1.5


def box_pitch(marking_widths: tuple[int, ...]) -> float:
    """The port pitch in whole M: wide enough for the longest marking.

    `marking_widths` are the widths in G of each port's marking (`derive.port_marking`, passed by the caller:
    the printed text), measured by the caller at the house text height (1 M). The longest,
    plus the 0.25 M wire offset and a gap, rounds up to whole M so ports stay on the grid.
    """
    return float(max(PORT_PITCH, math.ceil(max(marking_widths, default=0) / G_PER_MODULE + 0.5)))


_POLE_FORMAT = "{port}{k}"
# The pole's port on each flat side: `a` on top, `b` on the bottom (generic-box-pole.toml).
_POLE_PORT = {NORTH: "a", SOUTH: "b"}


def _poles(port_names: tuple[str, ...], sides: tuple[str, ...], widths: Mapping[str, int], pitch: float) -> tuple[tuple[Port, ...], dict[str, Slot]]:
    """The N and S ports and their marking slots from the repeated pole data, under the caller's names.

    The k-th name on a side takes the pole-k port of that side; the pole pitch is the box's port pitch. A marking
    reserves the pole's hair of width (the text sets the rest); an unmarked port reserves none.
    """
    row = {side: [name for name, one in zip(port_names, sides, strict=True) if one == side] for side in _POLE_PORT}
    poles = repeat(replace(BOX_POLE, pole_pitch=int(pitch)), max(map(len, row.values())), port_format=_POLE_FORMAT)
    ports = {p.id: p for p in poles.ports}
    slots = {s.id: s for s in poles.slots}
    kept = {name: pole_port(k, _POLE_PORT[side], _POLE_FORMAT) for side, names in row.items() for k, name in enumerate(names, 1)}
    return (
        tuple(replace(ports[kept[name]], id=name) for name in port_names),
        {
            name: replace(slots[marking_slot(kept[name])], id=marking_slot(name), **({} if widths[name] else {"box": (0.0, _TAG_HEIGHT)}))
            for name in port_names
        },
    )


def port_rooms(marking_widths: Mapping[str, int], connectors: frozenset[str] = frozenset(), *, turn: bool = False) -> tuple[float, dict[str, float]]:
    """The box's pitch in M, and the room a body with placed ports keeps past each port.

    The pitch comes from the pins printed under no connector; a connector pin (`-X1:1`) takes more room for itself.
    """
    port_names, widths = tuple(marking_widths), tuple(marking_widths.values())
    under = [name in connectors for name in port_names]
    base = box_pitch(() if turn else tuple(w for w, one in zip(widths, under, strict=True) if not one))
    rooms = (max(base, box_pitch((w,))) if one and not turn else base for w, one in zip(widths, under, strict=True))
    return base, dict(zip(port_names, rooms, strict=True))


def _columns(port_names: tuple[str, ...], sides: tuple[str, ...], rooms: dict[str, float]) -> tuple[float, ...]:
    """The pitch of each N and S column: the larger room of its two pins."""
    rows = ([rooms[n] for n, one in zip(port_names, sides, strict=True) if one == side] for side in _POLE_PORT)
    return tuple(max(column) for column in zip_longest(*rows, fillvalue=0))


def _poled(sides: tuple[str, ...], offsets: tuple[float, ...], columns: tuple[float, ...], *, turn: bool) -> bool:
    """Whether the box is flat with its N and S ports at one pitch, so the pole data makes them: no offsets, no turn, no E or W port."""
    return not offsets and not turn and len(set(columns)) == 1 and not any(one in _SIDE_SIDES for one in sides)


def with_mating_ports(symbol: Symbol, names: frozenset[str]) -> Symbol:
    """The box with a `<name>.mate` port across the body from each named N or S port."""
    across = {Direction.N: Direction.S, Direction.S: Direction.N}
    more = tuple(
        Port(id=f"{p.id}.mate", position=Point(p.position.x, -p.position.y), direction=across[p.direction])
        for p in symbol.ports
        if p.id in names and p.direction in across
    )
    return replace(symbol, ports=symbol.ports + more)


def _ports(
    port_names: tuple[str, ...],
    sides: tuple[str, ...],
    offsets: tuple[float, ...],
    columns: tuple[float, ...],
    height: float,
) -> tuple[Port, ...]:
    """One N or S port per name on those sides: at its offset, else past the columns before it in its side's row."""
    row = {side: [name for name, one in zip(port_names, sides, strict=True) if one == side] for side in set(sides)}
    top, bottom = -height / 2, height / 2
    return tuple(
        Port(
            id=name,
            position=Point(x=offsets[i] if offsets else sum(columns[: row[side].index(name)], 0.0), y=top if side == NORTH else bottom),
            direction=_DIRECTION[side],
        )
        for i, (name, side) in enumerate(zip(port_names, sides, strict=True))
        if side not in _SIDE_SIDES
    )


def _side_ports(port_names: tuple[str, ...], sides: tuple[str, ...], left: float, right: float, first: float) -> tuple[Port, ...]:
    """One E or W port per name on those sides, on the body edge, the first at `first`, then one every `PORT_PITCH`."""
    row = {side: [name for name, one in zip(port_names, sides, strict=True) if one == side] for side in _SIDE_SIDES}
    return tuple(
        Port(
            id=name,
            position=Point(x=right if side == EAST else left, y=first + PORT_PITCH * row[side].index(name)),
            direction=_DIRECTION[side],
        )
        for name, side in zip(port_names, sides, strict=True)
        if side in _SIDE_SIDES
    )


def _body_width(ports: tuple[Port, ...], rooms: dict[str, float], columns: tuple[float, ...], base: float, *, spread: bool) -> float:
    """The body's width: past every port by its room when spread, else the columns and the last one again."""
    if not spread:
        return max(_MIN_BODY_WIDTH, sum(columns) + (columns[-1] if columns else base))
    return max(_MIN_BODY_WIDTH, max((p.position.x + rooms[p.id] for p in ports), default=base) + PORT_PITCH)


def _marks(ports: tuple[Port, ...], widths: Mapping[str, int], poled: dict[str, Slot], *, turn: bool) -> tuple[Slot, ...]:
    """A `marking.<port>` slot per port, as wide as its measured text (TEXT-BOX-MEASURED).

    Flat: E of its wire, just inside the body. Turned (PIN-MARK-PITCH): 1 M wide beside its wire, reading bottom-up along the body from its edge.
    """
    return tuple(poled[port.id] if poled else _mark(port, widths[port.id], turn=turn) for port in ports)


def _side_width(port_names: tuple[str, ...], sides: tuple[str, ...], marking_widths: tuple[int, ...]) -> float:
    """The body width in whole M that holds the W and E markings side by side inside, 0 with no E or W port."""
    wide = {side: max((w for _, one, w in zip(port_names, sides, marking_widths, strict=True) if one == side), default=0) for side in _SIDE_SIDES}
    if not any(one in _SIDE_SIDES for one in sides):
        return 0.0
    return float(math.ceil((wide[EAST] + wide[WEST]) / G_PER_MODULE + 4 * _MARK_OFFSET_X))


def _checked_sides(port_names: tuple[str, ...], sides: tuple[str, ...], offsets: tuple[float, ...]) -> tuple[str, ...]:
    """The sides of the ports (the default alternation when empty), once the offsets and the side letters are checked."""
    if offsets and len(offsets) != len(port_names):
        msg = f"offsets are one per port name, got {len(offsets)} for {len(port_names)}"
        raise SymbolsError(msg)
    sides = sides or default_sides(len(port_names))
    if bad := set(sides) - set(_DIRECTION):
        msg = f"sides are 'n', 's', 'e' or 'w', got {min(bad)!r}"
        raise SymbolsError(msg)
    return sides


def _side_start(sides: tuple[str, ...], marking_widths: tuple[int, ...], *, turn: bool) -> tuple[float, float]:
    """The first E or W port's distance below the top, and the body height.

    With N or S ports (R4194) the first stands one text height clear of their markings, and the body holds the rows below it.
    """
    mixed = any(one in _SIDE_SIDES for one in sides) and any(one not in _SIDE_SIDES for one in sides)
    reach = _MARK_TURN_EDGE + max(marking_widths, default=0) / G_PER_MODULE if turn else _MARK_OFFSET_Y + _TAG_HEIGHT / 2 + _MARK_OFFSET_X
    first = float(math.ceil(reach + _TAG_HEIGHT * _SIDE_CLEARANCE_TAGS)) if mixed else PORT_PITCH / 2
    rows = PORT_PITCH * max(sides.count(EAST), sides.count(WEST)) + 2 * (first - PORT_PITCH / 2)
    return first, max(_height(marking_widths, turn=turn), rows)


def _tag(left: float, right: float, top: float, *, sided: bool, north: bool) -> Slot:
    """The `tag` slot: E of the body; above it when an E or W port is in the way, centred; off its top left corner when N ports stand there too."""
    if sided and north:
        return Slot(id="tag", position=Point(left, top - _TAG_GAP), side=Direction.W, box=(_TAG_WIDTH, _TAG_HEIGHT))
    if sided:
        return Slot(id="tag", position=Point((left + right) / 2, top - _TAG_GAP), side=Direction.N, box=(_TAG_WIDTH, _TAG_HEIGHT))
    return Slot(id="tag", position=Point(x=right + _TAG_GAP, y=0), side=Direction.E, box=(_TAG_WIDTH, _TAG_HEIGHT))


def _mark(port: Port, width: int, *, turn: bool) -> Slot:
    x, edge = port.position.x, port.position.y
    if port.direction in (Direction.E, Direction.W):
        west = port.direction is Direction.W
        at = Point(x + (_MARK_OFFSET_X if west else -_MARK_OFFSET_X), edge)
        return Slot(id=marking_slot(port.id), position=at, side=Direction.E if west else Direction.W, box=(width / G_PER_MODULE, _TAG_HEIGHT))
    north = port.direction is Direction.N
    if not turn:
        box, at, side = (
            (width / G_PER_MODULE, _TAG_HEIGHT),
            Point(x + _MARK_OFFSET_X, edge + (_MARK_OFFSET_Y if north else -_MARK_OFFSET_Y)),
            Direction.E,
        )
        return Slot(id=marking_slot(port.id), position=at, side=side, box=box)
    at = Point(x + _MARK_TURN_X, edge + (_MARK_TURN_EDGE if north else -_MARK_TURN_EDGE))
    side = Direction.S if north else Direction.N
    return Slot(id=marking_slot(port.id), position=at, side=side, box=(_TAG_HEIGHT, width / G_PER_MODULE), turn=True)


def _height(marking_widths: tuple[int, ...], *, turn: bool) -> float:
    """The body height: 4 M, or for turned markings room for one from each edge, in whole even M."""
    if not turn:
        return _BODY_HEIGHT
    return max(_BODY_HEIGHT, 2.0 * math.ceil(max(marking_widths, default=0) / G_PER_MODULE + 0.5))


def generic_box(
    marking_widths: Mapping[str, int],
    sides: tuple[str, ...] = (),
    offsets: tuple[float, ...] = (),
    *,
    turn: bool = False,
    connectors: frozenset[str] = frozenset(),
) -> Symbol:
    """A labelled box with one port per name: N side (even index), S side (odd index).

    Args:
        marking_widths: each port name, in drawing order (the caller sorts), to the width in G of its
            marking, measured by the caller (the one text width); the pitch fits the longest.
        sides: "n", "s", "e" or "w" per port, overriding the alternating rule; empty alternates. "e" and "w" ports stand below "n" or "s" markings.
        offsets: each port's x in M, one per name; empty runs each side at the pitch. The body
            then ends one pitch past the last offset (model-0129).
        turn: the markings read bottom-up along the body, so the pitch is the plain one and the body grows to hold them.
        connectors: the port names printed under a connector; each takes its own room, the others the box's one pitch.

    Returns:
        A `Symbol` with `reference.number` `GENERIC_BOX_KEY`, a `tag` slot and `pole_pitch=None`.
    """
    port_names, widths = tuple(marking_widths), tuple(marking_widths.values())
    sides = _checked_sides(port_names, sides, offsets)
    base, rooms = port_rooms(marking_widths, connectors, turn=turn)
    flat = [one for one in sides if one not in _SIDE_SIDES]
    first, height = _side_start(sides, widths, turn=turn)
    columns = _columns(port_names, sides, rooms)
    body_x, body_top = -PORT_PITCH, -height / 2
    ports, poled_marks = (
        _poles(port_names, sides, marking_widths, columns[0])
        if port_names and _poled(sides, offsets, columns, turn=turn)
        else (_ports(port_names, sides, offsets, columns, height), {})
    )
    width = max(_body_width(ports, rooms, columns, base, spread=bool(offsets)), _side_width(port_names, sides, widths))
    body_right = body_x + width
    ports += _side_ports(port_names, sides, body_x, body_right, body_top + first)
    outline = Polyline(
        points=(Point(body_x, body_top), Point(body_right, body_top), Point(body_right, -body_top), Point(body_x, -body_top)),
        closed=True,
    )
    tag = _tag(body_x, body_right, body_top, sided=len(flat) < len(sides), north=NORTH in sides)
    return Symbol(
        name="Generic box",
        kind=SymbolKind.SYMBOL,
        status=Status.UNVERIFIED,
        reference=Reference(standard="generic", number=GENERIC_BOX_KEY),
        elements=(outline,),
        ports=ports,
        slots=(tag, *_marks(ports, marking_widths, poled_marks, turn=turn)),
        pole_pitch=None,
    )
