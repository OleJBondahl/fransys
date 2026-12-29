"""The hangings of one page: a box at each pin end the page draws, built once (layout-0395)."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from .anchors import deepest, folded, posed
from .band import arrow_box, split_stand
from .cut_drawn import mate_ends, mating_stands, wire_only
from .geometry import shift, sized, tag_lines_of, tagged, union
from .hang_levels import extra
from .hangings import Hanging
from .ref_kind import kind_of
from .route_env import pin_sides
from .sides import SIDE_STEP, step_out
from .values import Box, RefKind, StandClass

if TYPE_CHECKING:
    from collections.abc import Container, Iterable, Mapping, Sequence

    from .flow_values import Block
    from .pack import PlacedColumn
    from .sym_values import Sym
    from .values import Options, Orientation, PagePlan, PinRef, PlacementProblem, Ref, RefEnd, Side

    Key = tuple[str, str, Orientation]
    Page = tuple[int, frozenset[str], Mapping[PinRef, Mapping[Orientation, PinRef | None]], Mapping[PinRef, bool]]


def page_owners(plan: PagePlan, pcs: Mapping[str, PlacedColumn], blocks: Mapping[str, Block]) -> frozenset[str]:
    """The symbols the page holds: the cells of its columns and the anchors of its cards."""
    cells = {c.sym for pc in pcs.values() for lane in pc.lanes for c in lane}
    cards = {b.anchor for row in plan.rows for n in row.blocks if (b := blocks[n]).anchor}
    return frozenset(cells | cards)


def _marker_rel(options: Options, side: Side, pin: PinRef, kind: str) -> Box:
    """The marker's drawn box from its pin, as `text_ends.pin_stand` stands it."""
    return arrow_box(options, side, 0, 0, (pin, kind))


def _ends(refs: Iterable[Ref], page: int) -> Iterable[tuple[PinRef, str, int, RefEnd]]:
    """(pin, kind, ends of its ref, the end) of each drawn PIN-class end of the page, not an arrow's: those hang at their trunk (CL3)."""
    for ref in refs:
        if (kind := kind_of(ref)) is not RefKind.ARROW:
            for end in ref.ends:
                if end.pin is not None and end.page == page and end.stand is StandClass.PIN:
                    yield end.pin, str(kind), len(ref.ends), end


def _split_rel(fit: Options, side: Side, key: tuple[PinRef, str], end: RefEnd, *, turns: bool) -> Box:
    """The box of a marker at a split pin where it will stand, one grid further out: the room the placement keeps for it."""
    if key[1] != "tag":  # a tag's `fit` is already sized by its lines
        fit = sized(fit, key, end.also, end.far)
    box = arrow_box(fit, side, *split_stand(fit, side, key, turns=turns)[1], key)
    dx, dy = SIDE_STEP[side]
    grid = fit.wiring_grid
    return union(box, shift(box, dx * grid, dy * grid))


def _anchor_hangings(
    problem: PlacementProblem, owners: Container[str], by_pin: Mapping[tuple[str, str], Sequence[tuple[Orientation, Side]]]
) -> list[tuple[Key, Hanging]]:
    """The keyed Hanging of each anchor of the `owners` symbols, per orientation of its pin."""
    return [
        ((anchor.pin.sym, anchor.pin.pin, orient), Hanging(anchor.pin, side, rel, "anchor"))
        for anchor in posed(problem)
        if anchor.pin.sym in owners
        for orient, side in by_pin.get((anchor.pin.sym, anchor.pin.pin), ())
        if (rel := deepest(anchor, side)) is not None
    ]


def page_hangings(
    refs: Iterable[Ref],
    problem: PlacementProblem,
    options: Options,
    page: Page,
) -> Mapping[Key, tuple[Hanging, ...]]:
    """Per (symbol, pin, orientation), one Hanging per drawn thing at that pin.

    The plan's ends come first, in plan order, then the anchors of the page's symbols (`page`: number, owners, stands, splits).
    A marker hangs at the pin `stands` names (a mixed pin): `Hanging.pin`; a marker at a pin of `splits` where it will stand.
    """
    page_no, owners, stands, splits = page
    sides = pin_sides(problem)
    mating, mates = mating_stands(problem), mate_ends(problem)
    by_pin: dict[tuple[str, str], list[tuple[Orientation, Side]]] = {}
    for (sym, pin, orient), side in sides.items():
        by_pin.setdefault((sym, pin), []).append((orient, side))
    out: dict[Key, list[Hanging]] = {}
    for end, kind, ends, ref_end in _ends(refs, page_no):
        fit = tagged(options, tag_lines_of(options, ends), (end, ref_end.also, ref_end.far)) if kind == "tag" else options
        for orient, _ in by_pin.get((end.sym, end.pin), ()):
            at_mate = end in mating and kind == "stub" and not wire_only(end, ref_end.far, mates)
            pin = mating[end] if at_mate else stands.get(end, {}).get(orient) or end
            at = sides[pin.sym, pin.pin, orient]
            turns = splits.get(end) if pin == end else None
            rel = _marker_rel(fit, at, end, kind) if turns is None else _split_rel(fit, at, (end, kind), ref_end, turns=turns)
            out.setdefault((pin.sym, pin.pin, orient), []).append(Hanging(pin, at, rel, "mate" if at_mate else kind))
    for key, hanging in _anchor_hangings(problem, owners, by_pin):
        out.setdefault(key, []).append(hanging)
    return {key: tuple(hs) for key, hs in out.items()}


def _led(h: Hanging, leads: Container[PinRef], options: Options) -> Hanging:
    if h.kind == "anchor" or h.pin not in leads:
        return h
    by = step_out(h.side, 0, 0, options.wiring_grid)
    return h._replace(box_rel=shift(h.box_rel, *by))


def led(hangings: Mapping[Key, tuple[Hanging, ...]], leads: Container[PinRef], options: Options) -> Mapping[Key, tuple[Hanging, ...]]:
    """`hangings` with the markers at a lead pin a wiring grid further out, and a "lead" hanging from the pin over the lead and its markers."""
    out: dict[Key, tuple[Hanging, ...]] = {}
    for key, hs in hangings.items():
        shifted = tuple(_led(h, leads, options) for h in hs)
        spans: dict[tuple[PinRef, Side], Box] = {}
        for h in (h for h in shifted if h.kind != "anchor" and h.pin in leads):
            spans[h.pin, h.side] = union(spans.get((h.pin, h.side)) or _lead_box(h.side, options), h.box_rel)
        out[key] = (*shifted, *(Hanging(pin, side, box, "lead") for (pin, side), box in spans.items()))
    return out


def _lead_box(side: Side, options: Options) -> Box:
    """The box of a lead wire from a pin on `side`: one wiring grid out, no width."""
    x, y = step_out(side, 0, 0, options.wiring_grid)
    return Box(min(0, x), min(0, y), abs(x), abs(y))


def stack_extra(sym: Sym, options: Options, wired: Container[str]) -> int:
    """The G the fitted flags at the pins of `sym` stack beyond one level, the deepest view's (the cut's bound).

    A pin in `wired` (a column stands on it) hangs no marker: its fits stack nothing.
    """
    fits = [(pin, kind) for pin, kind in options.marker_boxes if pin is not None and pin.sym == sym.id and pin.pin not in wired]
    best = 0
    for view in sym.views.values():
        items = []
        for pin, kind in fits:
            turn = view.pins[next(i for i, p in enumerate(sym.pins) if p.id == pin.pin)]
            items.append((turn.dx, Hanging(pin, turn.side, _marker_rel(options, turn.side, pin, kind), kind)))
        best = max(best, extra(items, options.wiring_grid))
    return best


def fold_page(
    plain: Mapping[str, Sym],
    refs: Iterable[Ref],
    problem: PlacementProblem,
    page: Page,
    leads: tuple[Container[PinRef], Options],
) -> tuple[Mapping[Key, tuple[Hanging, ...]], dict[str, Sym]]:
    """The page's hangings and the symbols that hold them: the one fold chain, read by the cut and the placement."""
    options = leads[1]
    hangings = led(page_hangings(refs, problem, options, page), leads[0], options)
    return hangings, folded(plain, hangings, options.wiring_grid, posed(problem))


def anchor_folded(problem: PlacementProblem, options: Options) -> PlacementProblem:
    """The problem whose symbols hold the anchor hangings, as the placement folds them (layout-0420): the one footprint stage 4 and 5 both read."""
    plain = {s.id: s for s in problem.symbols}
    _, syms = fold_page(plain, (), problem, (0, frozenset(plain), {}, {}), ((), options))
    return replace(problem, symbols=tuple(syms[s.id] for s in problem.symbols))
