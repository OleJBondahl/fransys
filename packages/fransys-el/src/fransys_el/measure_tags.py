"""The measure half of the place-measure-replace loop: each tag sized as it prints at the laid places (R6604, R6614).

A contact off its coil's page prints the coil's place under its tag. That line exists only once every set is laid, so no room is
reserved for it: the laid pages are read, the tag and its line measured, and each tag that grew stands again alone (R6802);
only a tag that then meets something has its set solved again.
"""

from dataclasses import replace
from typing import TYPE_CHECKING

from fransys_model.derive import symbol_placements

from .drawn_ids import core_symbol_id
from .drawn_where import tag_places
from .kit_keys import function_of
from .placement_annexes import label_annexes, wider_annexes
from .placement_syms import lined_sym, strip_tags

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from fransys_layout.core import CoreLayout, PlacementProblem, Sym
    from fransys_layout.drawing import Drawing, DrawnText
    from fransys_model.kernel import Id, Model
    from fransys_model.layout import Page

    from .kit_keys import PickKey
    from .placement_env import Env
    from .scopes import DrawingScope

__all__ = ["moved_tags", "remeasured"]


def _tags(texts: Sequence[DrawnText]) -> list[DrawnText]:
    return [t for t in texts if t.kind == "TAG"]


def _grown(laid: Sym, printed: Sym, home: str) -> Sym:
    """`printed` when its label is wider or taller than the one `laid` in the set `home`; else `laid`, whose room holds the print."""
    if printed is laid:
        return laid
    was, now = laid.labels[home], printed.labels[home]
    return printed if now.w > was.w or now.h > was.h else laid


def remeasured(env: Env, laid: Model, part: PlacementProblem, scope: DrawingScope, drawn: Mapping[Id[Page], Drawing]) -> PlacementProblem | None:
    """`part` with its annexes sized to what its set's tags print in `drawn`; `None` when no tag prints larger than it was laid."""
    owners = {core_symbol_id(sym): (lead, sym) for lead, sym in env.ids.items()}
    ports = {sym: tuple(port for port, pin in env.pins.items() if pin.sym == sym) for _, sym in owners.values()}
    prints: dict[str, tuple[PickKey, list[list[str]]]] = {}
    for page, drawing in drawn.items():
        for held in (owners[t.owner] for t in _tags(drawing.texts) if t.owner in owners):
            function = function_of(env.model, held[0])
            here = next((at for at in symbol_placements(laid, function, ports[held[1]]) if at[0] == page), None)
            lines = [] if here is None else list(dict(tag_places(laid, function, here, ports[held[1]])))
            prints.setdefault(held[1], (held[0], []))[1].append(lines)
    home = "" if scope.of_unit is None else scope.of_unit.value
    lined = (lined_sym(env, prints[s.id][0], s, scope.of_unit, prints[s.id][1]) if s.id in prints else s for s in part.symbols)
    symbols = tuple(_grown(s, new, home) for s, new in zip(part.symbols, lined, strict=True))
    if symbols == part.symbols:
        return None
    options, tags = env.conventions.options, strip_tags(env)
    annexes = label_annexes(symbols, options, scope.home, tags)
    return replace(part, symbols=symbols, annexes=annexes, wider=wider_annexes(symbols, options, scope.home, tags))


def _moved(text: DrawnText, shifts: Mapping[tuple[str, int, int], tuple[int, int]]) -> DrawnText:
    """`text`, a TAG moved to its new corner when `shifts` names its owner and corner."""
    at = shifts.get((text.owner or "", text.box.x, text.box.y)) if text.kind == "TAG" else None
    return text if at is None else replace(text, box=replace(text.box, x=at[0], y=at[1]))


def moved_tags(drawn: Mapping[Id[Page], Drawing], was: CoreLayout, now: CoreLayout) -> dict[Id[Page], Drawing]:
    """`drawn` with the TAG text of each symbol whose label `now` stands elsewhere than `was` moved with it (R6802)."""
    shifts = {
        (core_symbol_id(a.owner), a.box.x, a.box.y): (b.box.x, b.box.y)
        for a, b in zip(was.annotations.annexes, now.annotations.annexes, strict=True)
        if a.box != b.box
    }
    return {page: replace(drawing, texts=tuple(_moved(t, shifts) for t in drawing.texts)) for page, drawing in drawn.items()}
