"""The symbol, pins, nodes and box spec of one pick (facts 1, 5 and 16), read from the layer."""

from typing import TYPE_CHECKING

from electrical_symbols import (
    box_marking_widths,
    box_pitch,
    default_order,
    generic_box,
    is_connector_marking,
    is_generic_box,
    is_mating_port,
    with_mating_ports,
)
from fransys_layout.core import BoxSpec, CoreError, Pin
from fransys_layout.symbols import library_symbol, symbol_shape
from fransys_model.derive import mate_pairs, port_potential_rank, stands_among
from fransys_model.kernel import natural_key

from .drawn_texts import box_marks
from .placement_kit import refuse
from .placement_sides import box_sides
lazy from .kit_keys import PickKey

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from fransys_layout.symbols import LibrarySymbol, Shape
    from fransys_model.kernel import Id
    from fransys_model.vocab import PowerKind, Terminal

    from .placement_env import Env
    from .placement_kit import Pick

__all__ = ["box_of", "mating_face", "narrows", "nodes_of", "pins_of", "shape_of", "symbol_of"]

EDGE = ("N", "S")

#: A rail whose potential no supply ranks draws below every ranked one.
UNRANKED = 1000


def narrows(env: Env, pick: Pick) -> bool:
    """Whether turning the markings of `pick`'s generic box narrows its pitch: it then has a second drawing."""
    if not is_generic_box(pick.key):
        return False
    return box_pitch(box_marking_widths(env.library, tuple(box_marks(env.model, pick).values()))) > box_pitch(())


def _box_symbol(env: Env, pick: Pick, *, turn: bool, offsets: tuple[float, ...] = ()) -> LibrarySymbol:
    """The generic box over the pick's port names; `offsets` (M) put its pins there and the body then ends past the last (model-0129)."""
    marks = box_marks(env.model, pick)
    names = default_order(marks, natural_key)
    widths = dict(zip(names, box_marking_widths(env.library, [marks[n] for n in names]), strict=True))
    connectors = frozenset(n for n in names if is_connector_marking(marks[n]))
    box = generic_box(widths, box_sides(env.model, env.kit, pick, names), offsets, turn=turn, connectors=connectors)
    mated = {port for _, a, b in mate_pairs(env.model) for port in (a, b)}
    return with_mating_ports(box, frozenset(name for port, name in pick.ports.items() if port in mated))


def symbol_of(env: Env, lead: PickKey, pick: Pick, *, turn: bool = False) -> LibrarySymbol:
    """The pick's library symbol in the view asked for; a generic box is built over the pick's port names, its markings turned when `turn`."""
    if is_generic_box(pick.key):
        return _box_symbol(env, pick, turn=turn)
    try:
        return library_symbol(env.library, pick.key, pick.poles)
    except CoreError as error:
        refuse(
            f"function {env.ids[lead]}, symbol {pick.key!r}",
            f"pick a library symbol: {error}",
            env.ids[lead],
        )


def shape_of(env: Env, lead: PickKey, pick: Pick, symbol: LibrarySymbol) -> Shape:
    """The symbol at R0; `ProblemError` for a pick naming a port the symbol lacks."""
    shape = symbol_shape(symbol, env.library)
    unknown = set(pick.ports.values()) - set(shape.pins)
    if unknown:
        refuse(
            f"function {env.ids[lead]}, symbol port {min(unknown)!r}",
            f"name a port of symbol {pick.key!r} in Pick.ports",
            env.ids[lead],
        )
    return shape


def nodes_of(shape: Shape) -> tuple[tuple[str, ...], ...]:
    """The pins that are one point, each node's pins and the nodes in natural order."""
    listed = {name for node in shape.nodes for name in node}
    alone = ((name,) for name in shape.pins if name not in listed)
    groups = (tuple(sorted(node, key=natural_key)) for node in (*shape.nodes, *alone))
    return tuple(sorted(groups, key=lambda node: natural_key(node[0])))


def pins_of(env: Env, pick: Pick, shape: Shape) -> tuple[Pin, ...]:
    """One `Pin` per symbol port, in natural order; the end bias and rank from its port's rail."""
    node_of = {name: index for index, node in enumerate(nodes_of(shape)) for name in node}
    port_of = {name: port for port, name in pick.ports.items()}
    power, face = stands_among(env.model, pick.ports), mating_face(shape.pins)
    return tuple(
        Pin(
            name,
            shape.pins[name].side,
            shape.pins[name].dx,
            shape.pins[name].dy,
            node_of[name],
            *_bias(env, port_of.get(name), power),
            face.get(name),
        )
        for name in sorted(shape.pins, key=natural_key)
    )


def _bias(env: Env, port: Id[Terminal] | None, power: Mapping[Id[Terminal], PowerKind]) -> tuple[int, int]:
    """The (end bias, end rank) of a pin on a power net; (0, 0) for any other pin."""
    if port is None or port not in power:
        return 0, 0
    rank = port_potential_rank(env.model, port)
    return env.conventions.end_bias[power[port].name], UNRANKED if rank is None else rank


def mating_face(ports: Iterable[str]) -> dict[str, str]:
    """Each box pin's mating port on the same symbol, `<pin>.mate`."""
    ports = set(ports)
    return {p: m for p in ports if not is_mating_port(p) and (m := f"{p}.mate") in ports}


def box_of(env: Env, pick: Pick, pins: tuple[Pin, ...], *, turn: bool = False) -> BoxSpec | None:
    """Fact 16: the movable pins of a generic box in printed-marking order, else `None`.

    `lead` and `tail` are the body beyond its first and last pin, measured on the box symdef draws with its pins placed.
    """
    if not is_generic_box(pick.key):
        return None
    edge = [p for p in pins if p.side in EDGE and not is_mating_port(p.id)]
    if not edge:
        return None
    marks = box_marks(env.model, pick)
    order = default_order({p.id: marks[p.id] for p in edge}, natural_key)
    x = {p.id: p.position.x for p in _box_symbol(env, pick, turn=turn).ports}
    ends = dict(zip(map({p.id: p.side for p in edge}.get, order), order, strict=True)).values()  # each edge's last pin, measured at the far end
    far = max(x[p.id] for p in edge)
    offsets = tuple(far if n in ends else x[n] for n in default_order(marks, natural_key))
    placed = symbol_shape(_box_symbol(env, pick, turn=turn, offsets=offsets), env.library)
    dx = [p.dx for p in placed.pins.values()]
    return BoxSpec(order, min(dx) - placed.body.x, placed.body.x + placed.body.w - max(dx))
