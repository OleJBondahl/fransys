"""The side of each pin of a generic box (BOX-SIDES): one pin over the other.

Rules in order: a part's `box_side` for each pin of its function; a pass-through box's stated line/load pair; item
functions of different V1 rank split (the first rank on N); a power pin keeps the side
`derive.pinned_box_sides` gives; the rest take the first half in marking order on N, the
other half on S. A bundle stays together. A hung box (`hung_on`) turns all pins to face its host's.
"""

from typing import TYPE_CHECKING, cast

from electrical_symbols import NORTH, SOUTH, default_order, is_generic_box
from fransys_model.derive import (
    box_pin_text,
    bundle_of,
    connected_ports,
    far_pins,
    hangs_on,
    item_of_port,
    item_unit,
    pinned_box_sides,
    port_function,
    side_order_key,
)
from fransys_model.kernel import natural_key

from .placement_forms import DRAWN_FORMS

if TYPE_CHECKING:
    from collections.abc import Hashable, Mapping, Sequence

    from fransys_model.kernel import Id, Model
    from fransys_model.vocab import Function, Terminal

    from .placement_kit import Pick, PickKey

__all__ = ["box_sides", "half_split", "hung_on"]


def _by_rank(model: Model, ports: Sequence[Id[Terminal]]) -> dict[Id[Terminal], str]:
    """The ports N when their function ranks first, else S; `{}` when every function ties, as when there are no ports."""
    fn = {p: cast("Id[Function]", port_function(model, p)) for p in ports}  # a box port has one
    rank = {p: side_order_key(model, fn[p]) for p in ports}
    first = min(rank.values(), default=None)
    if all(r == first for r in rank.values()):  # no ports, or every function ties: no split
        return {}
    return {p: NORTH if r == first else SOUTH for p, r in rank.items()}


def half_split(wired: Sequence[bool], bundles: Sequence[Hashable | None]) -> tuple[str, ...]:
    """The sides of pins in marking order: N until half of the `wired` ones are placed, by bundles.

    A pin nothing connects to follows the pin before it. A box keeps a loose pin (`None` in
    `bundles`) on each side. The model-free rule, shared by `box_sides` and the corpus dumper.
    """
    north = (sum(wired) + 1) // 2
    sides: list[str] = []
    placed: dict[Hashable, str] = {}
    seen = 0
    for is_wired, bundle in zip(wired, bundles, strict=True):
        side = placed.get(bundle) if bundle is not None else None
        side = side or (NORTH if seen < north else SOUTH)
        if bundle is not None:
            placed[bundle] = side
        sides.append(side)
        seen += is_wired
    loose = [i for i, bundle in enumerate(bundles) if bundle is None]
    if loose and len(sides) > 1 and len(set(sides)) == 1:  # one pin on each side
        other = SOUTH if NORTH in sides else NORTH
        sides[loose[-1] if other == SOUTH else loose[0]] = other
    return tuple(sides)


def _halves(model: Model, ports: Sequence[Id[Terminal]]) -> dict[Id[Terminal], str]:
    """`ports` in marking order on the sides `half_split` gives, read off the model."""
    wired = connected_ports(model)
    bundles = [(b[0] if (b := bundle_of(model, p, DRAWN_FORMS)) else None) for p in ports]
    return dict(zip(ports, half_split([p in wired for p in ports], bundles), strict=True))


def _own_sides(model: Model, pick: Pick, names: Sequence[str]) -> tuple[str, ...]:
    """The side of each box port in `names` (marking order): a part's box_side or line/load pair, rank split, power, halves."""
    port_of = {name: port for port, name in pick.ports.items()}
    ports = [port_of[name] for name in names]
    split = _by_rank(model, ports)
    pinned = pinned_box_sides(model, ports, stated_only=bool(split))
    free = [p for p in ports if pinned[p] is None]
    rest = split or (_halves(model, free) if len(free) == len(ports) else dict.fromkeys(free, SOUTH))
    return tuple(pinned[p] or rest[p] for p in ports)


def hung_on(model: Model, picks: Mapping[PickKey, Pick], pick: Pick) -> PickKey | None:
    """The key of the box pick of its own unit that `pick` hangs on (`derive.hangs_on`), or `None`."""
    if (host := hangs_on(model, tuple(pick.ports))) is None:
        return None
    far = {f for _, f in far_pins(model, tuple(pick.ports)) if port_function(model, f) == host}  # not its mate ends
    hosts = [k for k, p in picks.items() if is_generic_box(p.key) and far <= p.ports.keys()]
    if len(hosts) != 1:
        return None
    mine, theirs = (item_unit(model, item_of_port(model, next(iter(p.ports)))) for p in (pick, picks[hosts[0]]))
    return hosts[0] if mine == theirs else None


def box_sides(model: Model, picks: Mapping[PickKey, Pick], pick: Pick, names: Sequence[str]) -> tuple[str, ...]:
    """The side of each box port in `names`; a hung box's pins face the host pins they are wired to, a stated side winning."""
    host = hung_on(model, picks, pick)
    if host is None:
        return _own_sides(model, pick, names)
    there = picks[host]
    order = default_order({name: box_pin_text(model, port) for port, name in there.ports.items()}, natural_key)
    at = dict(zip(order, _own_sides(model, there, order), strict=True))
    faced = {at[there.ports[far]] for _, far in far_pins(model, tuple(pick.ports)) if far in there.ports}  # not its mate ends
    if len(faced) != 1:
        return _own_sides(model, pick, names)
    port_of = {name: port for port, name in pick.ports.items()}
    ports = [port_of[name] for name in names]
    stated = pinned_box_sides(model, ports, stated_only=True)
    facing = SOUTH if faced == {NORTH} else NORTH
    return tuple(stated[p] or facing for p in ports)
