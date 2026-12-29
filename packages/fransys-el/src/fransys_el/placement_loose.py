"""Symbols on no net and under no anchor: el leaves them off the page and says so (R336, R364)."""

from typing import TYPE_CHECKING

from fransys_model.derive import function_item, function_ports, is_rail_terminal, terminal_items
from fransys_model.kernel import render_id

from .kit_keys import function_of
from .placement_facts import mated_refs
from .placement_skips import Skipped, in_order, unwired_reason, wired_elsewhere
from .symbol_kit import hidden_functions, pin_functions
from .symbol_pins import shown_ports

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

    from fransys_layout.core import Anchor, Net, PinRef, Sym

    from .placement_env import Env
    from .placement_kit import PickKey, SymbolKit

__all__ = ["part_boxes", "touched_syms", "without_loose"]


def part_boxes(kit: SymbolKit, ids: Mapping[PickKey, str]) -> dict[str, str]:
    """The box of each symbol that is a part of a split box, both as symbol ids."""
    return {ids[k]: ids[pick.part_of] for k, pick in kit.items() if pick.part_of and k in ids}


def touched_syms(nets: Iterable[Net], anchors: Iterable[Anchor], mates: Iterable[tuple[PinRef, PinRef]], boxes: Mapping[str, str]) -> set[str]:
    """The symbols a net, an anchor or a mate touches, and every part of a box one of whose parts is (R7120)."""
    found = {p.sym for n in nets for p in n.pins} | {a.pin.sym for a in anchors} | {p.sym for m in mates for p in m}
    whole = {boxes[s] for s in found if s in boxes}
    return found | {s for s, box in boxes.items() if box in whole}


def without_loose(env: Env, syms: Sequence[Sym], nets: Sequence[Net], anchors: Sequence[Anchor]) -> tuple[tuple[Sym, ...], tuple[Skipped, ...]]:
    """The symbols a net, anchor or mate touches, and a `Skipped` per function whose symbol none does.

    A spare if its item keeps another or it is declared `unused=`; else FUNCTION_UNWIRED, none for a rail, earthed or hidden terminal (R911, R5158).
    A unit's boundary function is never loose (model-0426, R3956): its symbol is kept with its pins open, a rail terminal aside.
    """
    item = {f: function_item(env.model, function_of(env.model, f)) for f in env.owner}
    edge = {sid for f, sid in env.owner.items() if function_of(env.model, f) in env.boundary and not is_rail_terminal(env.model, item[f])}
    touched = touched_syms(nets, anchors, mated_refs(env), part_boxes(env.kit, env.ids)) | edge
    kept = tuple(s for s in syms if s.id in touched)
    gone = {s.id for s in syms} - touched
    quiet = {f for f, sid in env.owner.items() if sid in env.earthed_or_hidden and item[f] in terminal_items(env.model)}
    live = {item[f] for f, sid in env.owner.items() if sid in touched}
    lost = {
        Skipped("function", render_id(f), unwired_reason(env.model, function_of(env.model, f), kept_sibling=item[f] in live))
        for f, sid in env.owner.items()
        if sid in gone and f not in quiet and not is_rail_terminal(env.model, item[f]) and not wired_elsewhere(env.model, function_of(env.model, f))
    }
    # no symbol at all: a hidden function (R5236), or a connector as pins with none shown; a unit's boundary one is never loose
    shown = shown_ports(env.model)
    unpicked = (f for f in pin_functions(env.model) if f not in env.boundary and shown.isdisjoint(function_ports(env.model, f)))
    bare = {*hidden_functions(env.model), *unpicked}
    for f in (f for f in bare if not wired_elsewhere(env.model, f)):
        lost.add(Skipped("function", render_id(f), unwired_reason(env.model, f, kept_sibling=function_item(env.model, f) in live)))
    return kept, in_order(lost)
