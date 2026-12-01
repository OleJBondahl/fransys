"""A generic box's ports: their names, order and sides, and the grid they stand on.

Layout and render both draw the box from these, so a name, a side or a pitch has one spelling.
"""

from typing import TYPE_CHECKING, Any

from symdef import body_box

from electrical_symbols._library import LIBRARY

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable

# A placement's symbol key is the generic box's `reference.number`.
GENERIC_BOX_KEY = "generic-box"

# Grid units in one module unit (M, DESIGN 6.1): a read of the library's one home (library.toml).
G_PER_MODULE = LIBRARY.grid.divisions_per_module
WIRING_GRID = 8  # G: ports and wire segments sit on multiples of this (the libraries' 1 M grid)
# The box's geometry is the data of its frame symbol (generic-box-frame.toml): its body is the minimum
# box, and the distance between its ports a and b is the pitch (M) of a port row.
BOX_FRAME = LIBRARY.get("generic-box-frame")
BOX_BODY = body_box(BOX_FRAME)
BOX_PORTS = {port.id: port for port in BOX_FRAME.ports}
PORT_PITCH = float(BOX_PORTS["b"].position.x - BOX_PORTS["a"].position.x)
PORT_PITCH_G = int(PORT_PITCH * G_PER_MODULE)

NORTH, SOUTH, EAST, WEST = "n", "s", "e", "w"


def is_generic_box(key: str) -> bool:
    """Whether the symbol `key` is the labelled-box placeholder."""
    return key == GENERIC_BOX_KEY


def box_port_name(function: str, port: str) -> str:
    """An item view's box port: `<function>.<port>`, the one place that name is built."""
    return f"{function}.{port}"


def box_port_marking(name: str) -> str:
    """The marking printed beside a box port: `name` after the last `.` (an item view's port)."""
    return name.rsplit(".", 1)[-1]


def marking_slot(port: str) -> str:
    """The slot id that prints a port's marking on a box or a drawn symbol: `marking.<port>`."""
    return f"marking.{port}"


def default_sides(count: int) -> tuple[str, ...]:
    """The sides `count` ports take when none are chosen: N, S, N, S, ... in drawing order."""
    return tuple(NORTH if i % 2 == 0 else SOUTH for i in range(count))


def draw_order(x: float, side: str) -> tuple[float, bool]:
    """A port's sort key in drawing order: left to right, N before S at one x."""
    return (x, side != NORTH)


def default_order(names: Iterable[str], key: Callable[[str], Any] = str) -> tuple[str, ...]:
    """The drawing order of box ports nobody ordered: by `key` of the printed marking.

    The caller passes the natural key (`natural_key`), so `A2` stands before `A10`; the function
    in an item view's `<function>.<port>` name never counts (layout-0250).
    """
    return tuple(sorted(names, key=lambda name: (key(box_port_marking(name)), name)))
