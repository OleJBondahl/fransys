"""The generic-box picks of the symbol kit: a boxed function alone, or an item box (el-0006).

The split of an item's boxed functions into one box is `derive.item_box_views`; nothing here
re-derives it. A boxed function is one no authored choice or symbol rule names.
"""

from typing import TYPE_CHECKING

from electrical_symbols import GENERIC_BOX_KEY, default_order
from fransys_model.derive import (
    BoxCandidate,
    box_port_text,
    function_ports,
    item_box_views,
    port_function,
    port_name,
)
from fransys_model.kernel import natural_key, render_id

from .drawn_texts import box_marks
from .kit_keys import box_ports
from .placement_kit import Pick

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping
    from collections.abc import Set as AbstractSet

    from fransys_model.kernel import Id, Model
    from fransys_model.vocab import Function, Terminal

    from .placement_kit import PickKey, SymbolKit

__all__ = ["box_picks", "named_picks", "split_boxes"]


def _candidate(model: Model, function: Function, channels: AbstractSet[Id[Function]]) -> BoxCandidate:
    """`band` decides only a view's kind, which a pick does not read."""
    return BoxCandidate(
        function=function.id,
        item=function.item,
        key=(function.name, render_id(function.id)),
        band="",
        plc_channel=function.id in channels,
        pin=False,
        boxed=True,
        ports=function_ports(model, function.id),
        symbol="",
        symbol_ports=(),
    )


def box_picks(
    model: Model,
    boxed: Iterable[Function],
    channels: AbstractSet[Id[Function]],
    wired: AbstractSet[Id[Terminal]],
) -> dict[Id[Function], Pick]:
    """One generic-box pick per item box (on its lead) and per lone boxed function.

    An item box's ports are named `<function>.<port>`; a lone function's, by its port names. A
    PLC channel is in `channels`; `wired` (`derive.connected_ports`) decides a lone channel.
    """
    candidates = [_candidate(model, f, channels) for f in boxed]
    name_of = {f.function: f.key[0] for f in candidates}
    found: dict[Id[Function], Pick] = {}
    views = item_box_views(model, candidates, wired)
    for view in (v for v in views if not v.lone):
        names = {p: box_port_text(name_of[f], port_name(model, p)) for f in view.members for p in box_ports(model, f, *view.members)}
        rest = tuple(f for f in view.members if f != view.lead)
        found[view.lead] = Pick(GENERIC_BOX_KEY, 1, frozendict(names), rest)
    grouped = {f for view in views if not view.lone for f in view.members}
    for candidate in candidates:
        if candidate.function not in grouped:
            names = {p: port_name(model, p) for p in box_ports(model, candidate.function)}
            found[candidate.function] = Pick(GENERIC_BOX_KEY, 1, frozendict(names))
    return found


def named_picks(
    model: Model, table: Mapping[Id[Function], Function], kit: dict[Id[Function], Pick], wired: AbstractSet[Id[Terminal]]
) -> dict[Id[Function], Pick]:
    """`kit` with each item whose functions all name one symbol on distinct ports drawn as one view on its lead (stages D5, the PSU)."""
    candidates = [
        BoxCandidate(
            function=f,
            item=table[f].item,
            key=(table[f].name, render_id(f)),
            band="",
            plc_channel=False,
            pin=False,
            boxed=False,
            ports=function_ports(model, f),
            symbol=pick.key,
            symbol_ports=tuple(pick.ports[p] for p in function_ports(model, f)),
        )
        for f, pick in kit.items()
        if pick.poles == 1 and not pick.members
    ]
    merged = dict(kit)
    for view in (v for v in item_box_views(model, candidates, wired) if v.named):
        picks = [kit[f] for f in view.members]
        for f in view.members:
            del merged[f]
        merged[view.lead] = Pick(
            picks[0].key, 1, frozendict({p: s for pick in picks for p, s in pick.ports.items()}), tuple(f for f in view.members if f != view.lead)
        )
    return merged


def split_boxes(model: Model, kit: Mapping[PickKey, Pick], room: Mapping[PickKey, int]) -> tuple[SymbolKit, dict[PickKey, PickKey]]:
    """`kit` with each box of `room` drawn as parts of at most that many pins, in marking order, and each key's box.

    The first part keeps the box's key, each later one is keyed by its first port; a member function goes with its first port.
    """
    found, home = dict(kit), {k: k for k in kit}
    for key, step in room.items():
        pick = kit[key]
        port_of = {name: port for port, name in pick.ports.items()}
        ports = [port_of[n] for n in default_order(box_marks(model, pick), natural_key)]
        left = set(pick.members)
        for at in range(0, len(ports), step):
            chunk = ports[at : at + step]
            mine = tuple(f for f in dict.fromkeys(port_function(model, p) for p in chunk) if f in left)
            left -= set(mine)
            part = key if at == 0 else chunk[0]
            found[part], home[part] = Pick(pick.key, 1, frozendict({p: pick.ports[p] for p in chunk}), mine, key), key
    return frozendict(found), home
