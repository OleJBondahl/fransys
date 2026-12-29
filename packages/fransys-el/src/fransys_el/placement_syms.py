"""One `Sym` per picked function: geometry, footprint, sizes and the facts it is read by."""

from dataclasses import replace
from typing import TYPE_CHECKING

from electrical_symbols import is_generic_box
from fransys_layout.core import BoxSpec, Orientation, Pin, Size, Sym
from fransys_layout.symbols import Ask, symbol_views
from fransys_model.derive import (
    function_item,
    item_kind,
    layered,
    printed_strip_tag,
    printed_tag,
    strip_of,
)

from .kit_keys import PickKey, function_of
from .placement_groups import group_of
from .placement_pins import box_of, narrows, nodes_of, pins_of, shape_of, symbol_of
from .placement_where import where_room
from .scopes import drawing_scopes
from .write_markings import marking_slots

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping, Sequence

    from fransys_layout.symbols import LibrarySymbol
    from fransys_model.kernel import Id
    from fransys_model.vocab import Unit

    from .placement_env import Env
    from .placement_kit import Pick

__all__ = ["lined_sym", "strip_tags", "syms_of"]

PLAIN: tuple[Orientation, ...] = ("R0", "R180")
BOX: tuple[Orientation, ...] = ("R0",)


def _labels(env: Env, symbol: LibrarySymbol, ask: Ask, whole: Size, texts: Mapping[str, str]) -> dict[str, Size]:
    """The label size per set that draws the symbol: the tag text each set's unit prints (`texts`), "" the whole model's."""
    if not (whole.w or whole.h):
        return {"": whole} | dict.fromkeys(texts, whole)  # no tag slot: zero in every set
    one = replace(ask, orientations=())  # the label is the text's: no view is measured
    return {"": whole} | {k: symbol_views(symbol, env.library, replace(one, text=t)).label for k, t in texts.items()}


def _wider(env: Env, symbol: LibrarySymbol, ask: Ask, lead: PickKey, homes: Collection[Id[Unit] | None]) -> tuple[dict[str, Size], ...]:
    """The label sizes again for a where-text page number of 2, 3, ... digits (R1883); none without a where-room."""
    one = replace(ask, orientations=())
    boxed = is_generic_box(env.kit[lead].key)
    texts = {"": printed_tag(env.model, lead, boxed=boxed)} | {u.value: printed_tag(env.model, lead, unit=u, boxed=boxed) for u in homes if u}
    rooms = [where_room(env, function_of(env.model, lead), digits) for digits in range(2, 2 + env.conventions.options.where_digit_rounds)]
    return tuple({k: symbol_views(symbol, env.library, replace(one, text=t + room)).label for k, t in texts.items()} for room in rooms if room)


def _full(env: Env, symbol: LibrarySymbol, ask: Ask, lead: PickKey, homes: Collection[Id[Unit] | None]) -> dict[str, Size]:
    """The label size per set of the full tag a terminal prints alone in its run (STRIP-TAG-ONCE); none for a symbol that is no strip terminal."""
    if strip_of(env.model, function_item(env.model, function_of(env.model, lead))) is None:
        return {}
    one = replace(ask, orientations=())
    room = where_room(env, function_of(env.model, lead))
    texts = {"": printed_tag(env.model, lead, alone=True)} | {u.value: printed_tag(env.model, lead, unit=u, alone=True) for u in homes if u}
    return {k: symbol_views(symbol, env.library, replace(one, text=t + room)).label for k, t in texts.items()}


def _ask(env: Env, lead: PickKey, pick: Pick, pins: tuple[Pin, ...], box: BoxSpec | None) -> Ask:
    """What symdef is asked about `lead`'s symbol drawn as `pick`: its pins, tag text and the markings."""
    function = function_of(env.model, lead)
    marks = marking_slots(env.model, pick, env.library)
    return Ask(
        BOX if box else PLAIN,
        [p.id for p in pins],
        "tag",
        printed_tag(env.model, lead, boxed=is_generic_box(pick.key)) + where_room(env, function),
        env.conventions.text_height,
        strip_of(env.model, function_item(env.model, function)) is not None,
        marks,
    )


def strip_tags(env: Env) -> dict[str, dict[str, Size]]:
    """Per strip, the size of the tag its runs print once (STRIP-TAG-ONCE), per set like `Sym.labels`, measured at the strip's first terminal."""
    homes = [s.of_unit for s in drawing_scopes(env.model, env.kit) if s.of_unit]
    found: dict[str, dict[str, Size]] = {}
    for lead in env.ids:
        strip = strip_of(env.model, function_item(env.model, function_of(env.model, lead)))
        if strip is None or strip.value in found:
            continue
        pick = env.kit[lead]
        symbol = symbol_of(env, lead, pick)
        shape = shape_of(env, lead, pick, symbol)
        pins = pins_of(env, pick, shape)
        one = replace(_ask(env, lead, pick, pins, box_of(env, pick, pins)), orientations=())
        texts = {"": printed_strip_tag(env.model, lead)} | {u.value: printed_strip_tag(env.model, lead, unit=u) for u in homes}
        found[strip.value] = {k: symbol_views(symbol, env.library, replace(one, text=t)).label for k, t in texts.items()}
    return found


def _lined_label(env: Env, lead: PickKey, unit: Id[Unit] | None, prints: Collection[Sequence[str]], *, turn: bool) -> Size:
    """The label of `lead`'s tag as the set of `unit` prints it with the lines of each of `prints` under it, the larger of them."""
    pick = env.kit[lead]
    symbol = symbol_of(env, lead, pick, turn=turn)
    pins = pins_of(env, pick, shape_of(env, lead, pick, symbol))
    one = replace(_ask(env, lead, pick, pins, box_of(env, pick, pins, turn=turn)), orientations=())
    tag = printed_tag(env.model, lead, unit=unit, boxed=is_generic_box(pick.key))
    sizes = [symbol_views(symbol, env.library, replace(one, text="\n".join((tag, *lines)))).label for lines in prints]
    return Size(max(s.w for s in sizes), max(s.h for s in sizes))


def _sized_to(sym: Sym, home: str, size: Size) -> Sym:
    """`sym` with `size` as its label in `home` and no `wider` rung there under it: a set may be laid from a rung (R7277)."""
    wider = tuple(frozendict({**rung, home: Size(max(rung[home].w, size.w), max(rung[home].h, size.h))}) for rung in sym.wider)
    return replace(sym, labels=frozendict({**sym.labels, home: size}), wider=wider)


def lined_sym(env: Env, lead: PickKey, sym: Sym, unit: Id[Unit] | None, prints: Collection[Sequence[str]]) -> Sym:
    """`sym`, its label in the sets of `unit` measured as its tag with its printed lines (R6614); `narrow`'s too."""
    home = "" if unit is None else unit.value
    slim = sym.narrow
    narrow = slim and _sized_to(slim, home, _lined_label(env, lead, unit, prints, turn=True))
    return replace(_sized_to(sym, home, _lined_label(env, lead, unit, prints, turn=False)), narrow=narrow)


def _sym(env: Env, lead: PickKey, pick: Pick, homes: Collection[Id[Unit] | None] = ()) -> Sym:
    """The `Sym` of `lead` drawn as `pick`, its second drawing in `narrow` where `narrows`.

    `homes` are the units of the sets that draw it: its label is measured for each as that set prints the tag.
    """
    sym = _drawn(env, lead, pick, homes)
    if narrows(env, pick):
        sym = replace(sym, narrow=_drawn(env, lead, pick, homes, turn=True))
    return sym


def _drawn(env: Env, lead: PickKey, pick: Pick, homes: Collection[Id[Unit] | None], *, turn: bool = False) -> Sym:
    """The `Sym` of `lead` drawn as its symbol, a generic box's markings turned when `turn`."""
    symbol = symbol_of(env, lead, pick, turn=turn)
    shape = shape_of(env, lead, pick, symbol)
    pins = pins_of(env, pick, shape)
    box = box_of(env, pick, pins, turn=turn)
    function = function_of(env.model, lead)
    item = function_item(env.model, function)
    strip = strip_of(env.model, item)
    label_values = layered(env.conventions.label, item_kind(env.model, item).value, "" if strip is None else "point_text")
    room = where_room(env, function)
    ask = _ask(env, lead, pick, pins, box)
    drawn = symbol_views(symbol, env.library, ask)
    return Sym(
        id=env.ids[lead],
        group=group_of(env.model, function),
        labels=_labels(
            env, symbol, ask, drawn.label, {u.value: printed_tag(env.model, lead, unit=u, boxed=is_generic_box(pick.key)) + room for u in homes if u}
        ),
        pins=pins,
        nodes=nodes_of(shape),
        views=drawn.views,
        box=box,
        row_group=None if strip is None else strip.value,
        far_rung=bool(label_values["far_rung"]),
        beside_upright=bool(label_values["beside_upright"]),
        item=item.value,
        rank=env.ranks[lead],
        wider=_wider(env, symbol, ask, lead, homes),
        alone=_full(env, symbol, ask, lead, homes),
    )


def syms_of(env: Env) -> tuple[Sym, ...]:
    """Every `Sym` in function order (`symbol_ids`)."""
    homes: dict[str, set[Id[Unit] | None]] = {}
    for scope in drawing_scopes(env.model, env.kit):
        for sid in scope.symbols:
            homes.setdefault(sid, set()).add(scope.of_unit)
    return tuple(_sym(env, lead, env.kit[lead], homes.get(env.ids[lead], ())) for lead in env.ids)  # env.ids stands in function order (model-0396)
