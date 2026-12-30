"""One `Sym` per picked function: geometry, footprint, sizes and the facts it is read by."""

from dataclasses import replace
from typing import TYPE_CHECKING, cast

from electrical_symbols import is_generic_box
from fransys_layout.core import BoxSpec, CableCore, Orientation, Pin, Size, Sym
from fransys_layout.symbols import Ask, label_sizes, symbol_views
from fransys_model.derive import (
    conductor_cables,
    conductor_ends,
    function_item,
    item_kind,
    item_tag_text,
    layered,
    port_function,
    printed_strip_tag,
    printed_tag,
    strip_of,
)

from .kit_keys import PickKey, function_of
from .placement_groups import group_of
from .placement_pins import box_of, narrows, nodes_of, pins_of, shape_of, symbol_of
from .placement_where import least_line, where_room
from .scopes import drawing_scopes
from .write_markings import marking_slots

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping

    from fransys_layout.symbols import LibrarySymbol
    from fransys_model.kernel import Id
    from fransys_model.vocab import Function, Item, Terminal, Unit

    from .placement_env import Env
    from .placement_kit import Pick

__all__ = ["cable_cores", "lined_sym", "strip_tags", "syms_of"]

PLAIN: tuple[Orientation, ...] = ("R0", "R180")
BOX: tuple[Orientation, ...] = ("R0",)


def _labels(env: Env, symbol: LibrarySymbol, ask: Ask, whole: Size, texts: Mapping[str, str]) -> dict[str, Size]:
    """The label size per set that draws the symbol: the tag text each set's unit prints (`texts`), "" the whole model's."""
    if not (whole.w or whole.h):
        return {"": whole} | dict.fromkeys(texts, whole)  # no tag slot: zero in every set
    one = replace(ask, orientations=())  # the label is the text's: no view is measured
    return {"": whole} | {k: symbol_views(symbol, env.library, replace(one, text=t)).label for k, t in texts.items()}


def _strip(env: Env, lead: PickKey) -> Id[Item] | None:
    """The strip of `lead`'s terminal, None for a symbol that is no strip terminal."""
    return strip_of(env.model, function_item(env.model, function_of(env.model, lead)))


def _full(env: Env, symbol: LibrarySymbol, ask: Ask, lead: PickKey, homes: Collection[Id[Unit] | None]) -> dict[str, Size]:
    """The label size per set of the full tag a terminal prints alone in its run (STRIP-TAG-ONCE); none for a symbol that is no strip terminal."""
    if _strip(env, lead) is None:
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
        strip = _strip(env, lead)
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


def _lined_label(env: Env, lead: PickKey, unit: Id[Unit] | None, prints: Collection[list[str]], form: str = "") -> Size:
    """The label of `lead`'s tag as the set of `unit` prints it with the lines of each of `prints` under it, the larger; `form` "turn" or "alone"."""
    pick, turn = env.kit[lead], form == "turn"
    symbol = symbol_of(env, lead, pick, turn=turn)
    pins = pins_of(env, pick, shape_of(env, lead, pick, symbol))
    one = replace(_ask(env, lead, pick, pins, box_of(env, pick, pins, turn=turn)), orientations=())
    tag = printed_tag(env.model, lead, unit=unit, alone=form == "alone", boxed=is_generic_box(pick.key))
    sizes = [symbol_views(symbol, env.library, replace(one, text="\n".join((tag, *lines)))).label for lines in prints]
    return Size(max(s.w for s in sizes), max(s.h for s in sizes))


def _sized_to(sym: Sym, home: str, size: Size) -> Sym:
    """`sym` with `size` as its label in `home`."""
    return replace(sym, labels=frozendict({**sym.labels, home: size}))


def lined_sym(env: Env, lead: PickKey, sym: Sym, unit: Id[Unit] | None, prints: Collection[list[str]]) -> Sym:
    """`sym`, its label in the sets of `unit` measured as its tag with its printed lines (R6614); `narrow`'s and the full form's too."""
    home = "" if unit is None else unit.value
    narrow = sym.narrow and _sized_to(sym.narrow, home, _lined_label(env, lead, unit, prints, "turn"))
    alone = sym.alone and frozendict({**sym.alone, home: _lined_label(env, lead, unit, prints, "alone")})
    return replace(_sized_to(sym, home, _lined_label(env, lead, unit, prints)), narrow=narrow, alone=alone)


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
    tags = {"" if u is None else u.value: printed_tag(env.model, lead, unit=u, boxed=is_generic_box(pick.key)) for u in {None, *homes}}
    nodes = nodes_of(shape)
    repeats = box is None and len(nodes) == 1 < len(pins)  # its pins are one point: a wire may leave any of them
    return Sym(
        id=env.ids[lead],
        group=group_of(env.model, function),
        labels=_labels(env, symbol, ask, drawn.label, {k: t + room for k, t in tags.items() if k}),
        pins=pins,
        nodes=nodes,
        views=drawn.views,
        box=box,
        row_group=None if strip is None else strip.value,
        far_rung=bool(label_values["far_rung"]),
        beside_upright=bool(label_values["beside_upright"]),
        item=item.value,
        repeats=repeats,
        rank=env.ranks[lead],
        alone=_full(env, symbol, ask, lead, homes),
        lined=_least(env, symbol, ask, least_line(env, function), tags) if repeats else frozendict(),
    )


def _least(env: Env, symbol: LibrarySymbol, ask: Ask, line: str, tags: Mapping[str, str]) -> Mapping[str, Size]:
    """Per home, the label of its tag with `line`, the shortest where-line, under it, measured with `ask` (R7440 addition 1)."""
    one = replace(ask, orientations=())
    return frozendict({k: symbol_views(symbol, env.library, replace(one, text=f"{t}\n{line}")).label for k, t in tags.items()})


def syms_of(env: Env) -> tuple[Sym, ...]:
    """Every `Sym` in function order (`symbol_ids`)."""
    homes: dict[str, set[Id[Unit] | None]] = {}
    for scope in drawing_scopes(env.model, env.kit):
        for sid in scope.symbols:
            homes.setdefault(sid, set()).add(scope.of_unit)
    return tuple(_sym(env, lead, env.kit[lead], homes.get(env.ids[lead], ())) for lead in env.ids)  # env.ids stands in function order (model-0526)


def _device(env: Env, port: Id[Terminal]) -> str:
    """The key of the device `port` sits on: its function's item, the strip for a strip terminal."""
    item = function_item(env.model, cast("Id[Function]", port_function(env.model, port)))  # a conductor end has a function
    return (strip_of(env.model, item) or item).value


def cable_cores(env: Env) -> tuple[CableCore, ...]:
    """Each cable core whose two ends are drawn pins, with its cable's printed name measured per set."""
    homes = [s.of_unit for s in drawing_scopes(env.model, env.kit) if s.of_unit]
    height = env.conventions.text_height
    found = []
    for ident, cable in conductor_cables(env.model).items():
        a, b = conductor_ends(env.model, ident)
        if a not in env.pins or b not in env.pins:
            continue
        units = {"": None} | {u.value: u for u in homes}
        texts = {k: item_tag_text(env.model, cable, unit=u) for k, u in units.items()}
        sizes = {k: label_sizes(env.library, t, height) for k, t in texts.items()}
        found.append(CableCore(cable.value, env.pins[a], env.pins[b], _device(env, a), _device(env, b), frozendict(sizes)))
    return tuple(found)
