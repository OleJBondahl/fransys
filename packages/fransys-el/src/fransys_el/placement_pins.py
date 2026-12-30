"""The symbol, pins, nodes and box spec of one pick (facts 1, 5 and 16), read from the layer."""

from typing import TYPE_CHECKING

from electrical_symbols import (
    G_PER_MODULE,
    box_marking_widths,
    box_pitch,
    default_order,
    default_sides,
    generic_box,
    is_connector_marking,
    is_generic_box,
    is_mating_port,
    port_rooms,
    with_mating_ports,
)
from fransys_layout.core import BoxSpec, CoreError, Pin
from fransys_layout.symbols import library_symbol, symbol_shape
from fransys_model.derive import mate_pairs, port_function, port_potential_rank, stands_among, takes_energy
from fransys_model.kernel import natural_key

from .drawn_texts import box_marks
from .placement_anchors import stand_extents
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

#: A rail whose potential no supply ranks draws below every ranked one.
UNRANKED = 1000


def narrows(env: Env, pick: Pick) -> bool:
    """Whether `pick`'s generic box has a second drawing: its markings, or what stands at a pin, ask more than the plain pitch."""
    if not is_generic_box(pick.key):
        return False
    marks = box_marks(env.model, pick)
    stands = _stands(env, pick, default_order(marks, natural_key)).values()
    return box_pitch((*box_marking_widths(env.library, tuple(marks.values())), *map(sum, stands))) > box_pitch(())


def _stands(env: Env, pick: Pick, names: tuple[str, ...]) -> dict[str, tuple[int, int]]:
    """The measured reach each side of what stands at each box pin of `names` (marking order)."""
    sides = box_sides(env.model, env.kit, pick, names) or default_sides(len(names))
    return stand_extents(env.model, pick.ports, dict(zip(names, sides, strict=True)), env.library, env.conventions.text_height)


def _spread(box: LibrarySymbol, sides: tuple[str, ...], stands: Mapping[str, tuple[int, int]]) -> tuple[float, ...]:
    """Each port's x in M once the gap between neighbours holds what reaches into it from both, `()` when no gap grows.

    A gap holds the right reach of its first pin and the left reach of its second, and is never under the box's own.
    """
    xs = {p.id: p.position.x for p in box.ports}
    rows = [[n for n, side in zip(xs, sides, strict=True) if side == one] for one in ("n", "s")]
    pitches = []
    for k in range(max(map(len, rows)) - 1):
        pairs = [(row[k], row[k + 1]) for row in rows if k + 1 < len(row)]
        needs = (box_pitch((stands.get(a, (0, 0))[1] + stands.get(b, (0, 0))[0],)) for a, b in pairs)
        pitches.append(max(xs[pairs[0][1]] - xs[pairs[0][0]], *needs))
    at = {name: sum(pitches[:i]) for row in rows for i, name in enumerate(row)}
    return () if all(at[n] == xs[n] for n in at) else tuple(at.get(n, 0.0) for n in xs)


def _marked(env: Env, pick: Pick) -> tuple[dict[str, int], frozenset[str]]:
    """Each box port's marking width in G, in marking order, and the ports printed under a connector."""
    marks = box_marks(env.model, pick)
    names = default_order(marks, natural_key)
    widths = dict(zip(names, box_marking_widths(env.library, [marks[n] for n in names]), strict=True))
    return widths, frozenset(n for n in names if is_connector_marking(marks[n]))


def _box_symbol(env: Env, pick: Pick, *, turn: bool, offsets: tuple[float, ...] = ()) -> LibrarySymbol:
    """The generic box over the pick's port names; `offsets` (M) put its pins there and the body then ends past the last (model-0129)."""
    widths, connectors = _marked(env, pick)
    names = tuple(widths)
    sides = box_sides(env.model, env.kit, pick, names)
    box = generic_box(widths, sides, offsets, turn=turn, connectors=connectors)
    if not offsets and not turn:  # the narrow drawing keeps the plain pitch
        spread = _spread(box, sides or default_sides(len(names)), _stands(env, pick, names))
        box = generic_box(widths, sides, spread, turn=turn, connectors=connectors) if spread else box
    mated = {port for _, a, b in mate_pairs(env.model) for port in (a, b)}
    return with_mating_ports(box, frozenset(name for port, name in pick.ports.items() if port in mated))


def symbol_of(env: Env, lead: PickKey, pick: Pick, *, turn: bool = False) -> LibrarySymbol:
    """The pick's library symbol in the view asked for; a generic box is built over the pick's port names, its markings turned when `turn`."""
    if is_generic_box(pick.key):  # built at its own pin x, as the drawing builds it, so it has one width
        x = {p.id: p.position.x for p in _box_symbol(env, pick, turn=turn).ports}
        return _box_symbol(env, pick, turn=turn, offsets=tuple(x[n] for n in default_order(box_marks(env.model, pick), natural_key)))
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
            _input_of(env, port_of.get(name)),
        )
        for name in sorted(shape.pins, key=natural_key)
    )


def _input_of(env: Env, port: Id[Terminal] | None) -> str | None:
    """The function `port` takes energy into (R6971), else None."""
    function = None if port is None else port_function(env.model, port)
    return function.value if function is not None and takes_energy(env.model, function) else None


def _bias(env: Env, port: Id[Terminal] | None, power: Mapping[Id[Terminal], PowerKind]) -> tuple[int, int]:
    """The (end bias, end rank) of a pin on a power net; (0, 0) for any other pin."""
    if port is None or port not in power:
        return 0, 0
    rank = port_potential_rank(env.model, port)
    return env.conventions.end_bias[power[port].name], UNRANKED if rank is None else rank


def mating_face(ports: Iterable[str]) -> dict[str, str]:
    """Each pin's mating port on the same symbol: a box pin's `<pin>.mate`, else a contact's `mate` beside its `in`."""
    ports = set(ports)
    faces = {p: _face(p, ports) for p in ports if not is_mating_port(p)}
    return {p: m for p, m in faces.items() if m in ports}


def _face(pin: str, ports: set[str]) -> str:
    """A box pin may itself be named `in`, so `<pin>.mate` is asked first."""
    if f"{pin}.mate" in ports or pin.rsplit(".", 1)[-1] != "in":
        return f"{pin}.mate"
    return f"{pin.removesuffix('in')}mate"


def box_of(env: Env, pick: Pick, pins: tuple[Pin, ...], *, turn: bool = False) -> BoxSpec | None:
    """Fact 16: the movable pins of a generic box in printed-marking order, else `None`.

    `lead` is the body before its first pin, measured on the box symdef draws; `tail` the room it keeps past each N and S pin.
    """
    if not is_generic_box(pick.key):
        return None
    edge = [p for p in pins if p.side in env.conventions.options.card_edges and not is_mating_port(p.id)]
    if not edge:
        return None
    marks = box_marks(env.model, pick)
    order = default_order({p.id: marks[p.id] for p in edge}, natural_key)
    shape = symbol_shape(_box_symbol(env, pick, turn=turn), env.library)
    widths, connectors = _marked(env, pick)
    _, rooms = port_rooms(widths, connectors, turn=turn)
    past = frozendict({p.id: int(rooms[p.id] * G_PER_MODULE) for p in pins if p.side in {"N", "S"} and not is_mating_port(p.id)})
    return BoxSpec(order, min(p.dx for p in shape.pins.values()) - shape.body.x, past)
