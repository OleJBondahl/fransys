"""The designation of each symbol as a core `Annex`: a corner of its body, top left first.

Owner 2026-10-18: a designation stands in a corner of its symbol, "top left by default"; a device's
stands level with its body first, a strip terminal's above or below it (R6643). The corners come from
`Options.corner_order`, each tried at the corner and one wiring step out, the turned tags after a strip
terminal's second corner or a device's last, the centred one last (LABEL-LADDER, R1812, R1831, R1849);
the text stage takes the first one free of every body, wire and earlier annex. A corner box keeps
`label_gap` plus its step beside the wire of the pins on its body edge (`Spot.clear`, R353),
so the step also clears a reference marker that stands on that wire.
"""

from dataclasses import replace
from itertools import chain
from typing import TYPE_CHECKING, Literal

from fransys_layout.core import Annex, Size, Spot

from .placement_kit import ProblemError, refuse

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from fransys_layout.core import Box, Options, Orientation, Sym

__all__ = ["label_annexes"]

Corner = Literal["TL", "TR", "BL", "BR"]

#: corner -> (at the body's bottom?, at its left?)
CORNERS: dict[Corner, tuple[bool, bool]] = {
    "BL": (True, True),
    "TL": (False, True),
    "BR": (True, False),
    "TR": (False, False),
}
#: G a device's name stands off its own body: level or turned beside it, and on a last rung below it (R6668)
LEVEL_OFF, BELOW_OFF = 4, 1


def corner_spot(corner: str, slack: int, size: Size, gap: int, *, rung: Literal["strip", "level", "last"] = "strip") -> Spot:
    """The spot at a body corner, `slack` from it, `gap` clear of the pin wire: above or below the body; a device's `level` rung beside it."""
    known = next((k for k in CORNERS if k == corner), None)
    if known is None:
        fix = f"Options.corner_order names one of {list(CORNERS)}"
        msg = f"unknown label corner {corner!r}"
        raise ProblemError(msg, fix)
    below, left = CORNERS[known]
    level = rung == "level"
    across = max(slack, LEVEL_OFF) if level else slack
    down = max(slack, BELOW_OFF) if rung == "last" else slack
    dx = across if left != level else -across - size.w
    dy = down if below != level else -size.h - slack
    return Spot(corner, known, dx, dy, "down", gap)


def turned_size(label: Size) -> Size:
    """The tag turned a quarter: the thickness by the reading length, the two of its upright size exchanged."""
    return Size(label.h, label.w)


def _ladder(label: Size, options: Options, body: Size | Box, *, far_rung: bool, beside_upright: bool) -> tuple[Spot, ...]:
    """The ladder (LABEL-PLACE 2): a strip terminal's corners around its turned pair; a device's level corners, then the turned ones.

    With `far_rung` (a `[layout.label]` value, a strip terminal's) the tag has one more rung at each corner a label height out, last of
    all (R4008). A device's last rungs are the corners above and below its body (LABEL-LADDER, R6643).
    """
    step = options.wiring_grid
    corners, last = (
        [[corner_spot(c, s, label, options.label_gap + s, rung=rung) for s in (0, step)] for c in options.corner_order]
        for rung in (("strip", "strip") if far_rung else ("level", "last"))
    )
    far = [corner_spot(c, label.h, label, options.label_gap + label.h) for c in options.corner_order] if far_rung and label.h > step else []
    turned = turned_size(label)
    old = () if far_rung else tuple(chain(*last))
    if not turned.w:
        return (*chain(*corners), *far, *old)
    out = -turned.w - (0 if far_rung else LEVEL_OFF)
    side = [Spot("TL", "TL", out, s, "down", options.label_gap, turned=True) for s in (0, step)]
    centred = Spot("TL", "TL", out, (body.h - turned.h) // 2, "down", options.label_gap, turned=True)
    level = (body.h - label.h) // 2
    beside = [Spot("TR", "TR", 0, level, "down"), Spot("TL", "TL", -label.w, level, "down")] if beside_upright else []
    before = 2 if far_rung else len(corners)  # the turned pair follows a strip terminal's second corner, a device's last
    column = (  # the tag turned in its own column: above its body, then below it left of its wire
        Spot("TL", "TL", (body.w - turned.w) // 2, -turned.h, "down", turned=True, column=True),
        Spot("BL", "BL", body.w // 2 - turned.w - 2, 0, "down", turned=True, column=True),
    )
    raised = [replace(side[0], dy=-2 * step)] if far_rung else []  # clears a two-line marker on the next terminal (R6466)
    return (*chain(*corners[:before]), *side, *chain(*corners[before:]), centred, *beside, *far, *old, *column, *raised)


def _annex(owner: str, sym: Sym, label: Size, options: Options) -> Annex:
    """`owner`'s `Annex` of `label` size, its ladder for each turn of `sym`."""
    turns: dict[Orientation, tuple[Spot, ...]] = {
        o: _ladder(label, options, v.body, far_rung=sym.far_rung, beside_upright=sym.beside_upright) for o, v in sym.views.items()
    }
    return Annex(owner, label, None, frozendict(turns), turned_size(label))


def _sym_annex(sym: Sym, home: str, options: Options) -> Annex:
    """`sym`'s `Annex`; a strip terminal's carries its full-form one as `alone` (STRIP-TAG-ONCE)."""
    annex = _annex(sym.id, sym, sym.labels[home], options)
    if sym.alone:
        annex = replace(annex, alone=_annex(sym.id, sym, sym.alone[home], options))
    if not sym.lined:
        return annex
    label, least = sym.labels[home], sym.lined[home]
    full = None
    if sym.alone:
        was = sym.alone[home]
        full = _annex(sym.id, sym, Size(max(was.w, least.w), was.h + max(least.h - label.h, 0)), options)
    under = _annex(sym.id, sym, Size(max(label.w, least.w), max(label.h, least.h)), options)
    return replace(annex, lined=replace(under, alone=full))


def label_annexes(syms: Sequence[Sym], options: Options, home: str, tags: Mapping[str, Mapping[str, Size]]) -> tuple[Annex, ...]:
    """One `Annex` per symbol, sized by its tag text as the set of unit `home` prints it ("" the whole model), in the order of `syms`.

    A strip's first terminal also gives
    the strip's `Annex`, sized by `tags`: the run tag template (STRIP-TAG-ONCE). A strip named like a symbol is refused.
    """
    strips: dict[str, Sym] = {}
    for s in syms:
        if s.row_group is not None and s.row_group in tags:
            strips.setdefault(s.row_group, s)
    if clash := next((s.id for s in syms if s.id in strips), None):
        refuse(f"strip {clash}", "a strip is named like a symbol: the run tag and the symbol's tag would share one annex owner", clash)
    return (
        *(_sym_annex(s, home, options) for s in syms),
        *(_annex(g, s, tags[g][home], options) for g, s in strips.items()),
    )
