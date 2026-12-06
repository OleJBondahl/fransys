"""The labelled-box placeholder for a function with no matching symbol rule or choice.

A real toolkit symbol, not a consumer's private struct (decision layout-0042).
"""

import math

from symdef import Direction, Point, Polyline, Port, Reference, Slot, Status, Symbol, SymbolKind

from electrical_symbols.box_ports import (
    BOX_BODY,
    BOX_FRAME,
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


def _ports(
    port_names: tuple[str, ...],
    sides: tuple[str, ...],
    offsets: tuple[float, ...],
    pitch: float,
    height: float,
) -> tuple[Port, ...]:
    """One N or S port per name on those sides: at its offset, else its place in its side's row at the pitch."""
    row = {side: [name for name, one in zip(port_names, sides, strict=True) if one == side] for side in set(sides)}
    top, bottom = -height / 2, height / 2
    return tuple(
        Port(
            id=name,
            position=Point(x=offsets[i] if offsets else pitch * row[side].index(name), y=top if side == NORTH else bottom),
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


def _body_width(ports: tuple[Port, ...], plain: float, pairs: int, *, spread: bool) -> float:
    """The body's width: past the last port by the plain pitch when spread, else per row pair."""
    if not spread:
        return max(_MIN_BODY_WIDTH, plain * pairs + plain)
    return max(_MIN_BODY_WIDTH, max((p.position.x for p in ports), default=0) + plain + PORT_PITCH)


def _marks(ports: tuple[Port, ...], widths: dict[str, int], *, turn: bool) -> tuple[Slot, ...]:
    """A `marking.<port>` slot per port, as wide as its measured text (TEXT-BOX-MEASURED).

    Flat: E of its wire, just inside the body. Turned (PIN-MARK-PITCH): 1 M wide beside its wire, reading bottom-up along the body from its edge.
    """
    return tuple(_mark(port, widths[port.id], turn=turn) for port in ports)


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
    port_names: tuple[str, ...],
    sides: tuple[str, ...] = (),
    offsets: tuple[float, ...] = (),
    *,
    marking_widths: tuple[int, ...],
    turn: bool = False,
) -> Symbol:
    """A labelled box with one port per name: N side (even index), S side (odd index).

    Args:
        port_names: Port names in drawing order (the caller sorts; this factory does not).
        sides: "n", "s", "e" or "w" per port, overriding the alternating rule; empty alternates. "e" and "w" ports stand below "n" or "s" markings.
        offsets: each port's x in M, one per name; empty runs each side at the pitch. The body
            then ends one pitch past the last offset (model-0129).
        marking_widths: the width in G of each port's marking, measured by the caller (the one
            text width); the pitch fits the longest.
        turn: the markings read bottom-up along the body, so the pitch is the plain one and the body grows to hold them.

    Returns:
        A `Symbol` with `reference.number` `GENERIC_BOX_KEY`, a `tag` slot and `pole_pitch=None`.
    """
    sides = _checked_sides(port_names, sides, offsets)
    pitch = box_pitch(() if turn else marking_widths)
    flat = [one for one in sides if one not in _SIDE_SIDES]
    first, height = _side_start(sides, marking_widths, turn=turn)
    pairs = max(flat.count(NORTH), flat.count(SOUTH))
    body_x, body_top = -PORT_PITCH, -height / 2
    ports = _ports(port_names, sides, offsets, pitch, height)
    width = max(_body_width(ports, pitch, pairs, spread=bool(offsets)), _side_width(port_names, sides, marking_widths))
    body_right = body_x + width
    ports += _side_ports(port_names, sides, body_x, body_right, body_top + first)
    outline = Polyline(
        points=(Point(body_x, body_top), Point(body_right, body_top), Point(body_right, -body_top), Point(body_x, -body_top)),
        closed=True,
    )
    tag = _tag(body_x, body_right, body_top, sided=len(flat) < len(sides), north=NORTH in sides)
    widths = dict(zip(port_names, marking_widths, strict=True))
    return Symbol(
        name="Generic box",
        kind=SymbolKind.SYMBOL,
        status=Status.UNVERIFIED,
        reference=Reference(standard="generic", number=GENERIC_BOX_KEY),
        elements=(outline,),
        ports=ports,
        slots=(tag, *_marks(ports, widths, turn=turn)),
        pole_pitch=None,
    )
