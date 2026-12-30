"""The arrow reserve: a row end that holds a planned arrow keeps `Options.marker.w` free beyond it.

One home for the number. Stage 4 widens a row's size with it; stage 5 widens the row's extent and
the arrow's fan span with it. A row end without an arrow reserves nothing.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, replace
from itertools import product
from typing import TYPE_CHECKING

from .band import arrow_hang, trunk_room
from .cut_costs import item_height
from .cut_end_rooms import arrow_ends, arrow_poles, arrow_room, cut_ends, stub_room
from .flow_values import is_bundle
from .geometry import marker_box_at, marker_reach, sized, stub_views
from .pack import attachments, box_edge
from .ref_kind import kind_of
from .values import RefKind, StandClass

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Iterator, Mapping, Sequence

    from .annex_values import Annex
    from .cut_end_rooms import CutEnd
    from .flow_values import Block, CutResult, Fan, FlowGraph, Rooms
    from .outputs import Trunk
    from .pack import Attached
    from .values import Box, Options, PagePlan, PinRef, Ref, RefEnd, RowPlan

    ArrowEnds = Mapping[tuple[int, str, int], tuple[tuple[int, tuple[PinRef, str]], ...]]  # (page, fan, row) -> (pole, key) of each right cut end


@dataclass(frozen=True, slots=True)
class RowReserve:
    """What a block's planned row keeps free: `x` beyond its row ends, `y` about its anchor for the annexes it owns (R1129).

    A column's own entry holds `legs` (each fan's x for its legs there) and `tail` (the last leg's overhang): a row adds the legs of a fan's columns.
    """

    x: int = 0
    y: int = 0
    legs: tuple[tuple[str, int], ...] = ()
    tail: int = 0


def reserve_x(reserves: Mapping[str | tuple[str, str], RowReserve], block: str, column: str | None = None) -> int:
    """The x the row of `column` of `block` keeps free, else the block's; 0 with no entry (the first round, or no arrow at its ends)."""
    key = (block, column) if column is not None and (block, column) in reserves else block
    return reserves[key].x if key in reserves else 0


def reserve_y(reserves: Mapping[str | tuple[str, str], RowReserve], block: str, column: str) -> int:
    """The y the row of `column` of `block` keeps free for the stub boxes at its trunk end; 0 with no entry (R1634)."""
    return reserves[block, column].y if (block, column) in reserves else 0


def legs_x(arrows: Mapping[str | tuple[str, str], RowReserve], block: str, columns: Iterable[str]) -> int:
    """The x the legs of `columns` of `block` take in one row: their legs added, and the widest last-leg overhang (R1618).

    The one sum the cut's row size and its wrap test both read; the placed row's exact figure is `row_legs`.
    """
    parts = [arrows[k] for c in columns if (k := (block, c)) in arrows]
    fans = Counter[str]()
    for p in parts:
        for fan, x in p.legs:
            fans[fan] += x
    return max(fans.values(), default=0) + max((p.tail for p in parts), default=0)


def keep_legs(
    held: Mapping[str | tuple[str, str], RowReserve], fresh: Mapping[str | tuple[str, str], RowReserve]
) -> dict[str | tuple[str, str], RowReserve]:
    """`fresh` with the legs of every column in `held` kept: each fan's x and the tail only grow across rounds (R1673).

    A pin that stood a leg in an earlier plan may stand none in the next and one again after; the reserve follows the larger, so the rounds end.
    """
    out = dict(fresh)
    for key, was in held.items():
        if was.legs:
            now = out.get(key, RowReserve())
            legs = dict(was.legs)
            legs |= {fan: max(x, legs.get(fan, 0)) for fan, x in now.legs}
            out[key] = replace(now, legs=tuple(legs.items()), tail=max(now.tail, was.tail))
    return out


def reserve(arrows: int, options: Options) -> int:
    """The x kept beyond a row end that holds `arrows` planned arrows."""
    if not arrows:
        return 0
    return marker_box_at(0, 0, options, "R0", (None, str(RefKind.ARROW))).w


def _end_box(c: CutEnd, options: Options) -> Box:
    """The measured keepout box, about its origin, at the cut end `c`: a stub's by its ledger lines (R1597), else the arrow's."""
    pin, kind = c.key
    if pin is None or kind == str(RefKind.ARROW):
        return marker_box_at(0, 0, options, "R0", (None, str(RefKind.ARROW)))
    facing = options.marker_facing[options.arrow_sides[int(not c.right)]]
    return marker_box_at(0, 0, sized(options, (pin, kind), c.end.also, c.end.far), facing, (pin, kind))


def end_widths(refs: Iterable[Ref], plan: PagePlan, fans: Iterable[Fan], row: int, options: Options) -> tuple[int, int]:
    """The x the cut ends of `fans` keep free at the (left, right) end of a row: the widest of their boxes (`_end_box`) and the arrow's.

    The arrow's `reserve` is the floor: a later cut may stand an arrow there.
    """
    out: list[int] = [0, 0]
    for c in cut_ends(refs, plan, fans, row):
        out[c.right] = max(out[c.right], _end_box(c, options).w, reserve(1, options))
    return out[0], out[1]


def _beside(row: RowPlan, i: int, step: int, attach: Attached, blocks: Mapping[str, Block]) -> str | None:
    """The column next to the i-th that way: one on another edge of its card stands over or under it, not beside it (BOX-SIDES)."""
    on = {c: (attach[c][0], box_edge(blocks, row, *attach[c][:2])) for c in row.columns if c in attach}
    card, edge = on.get(row.columns[i], (None, None))
    rest = (row.columns[j] for j in range(i + step, len(row.columns) if step > 0 else -1, step))
    return next((c for c in rest if c not in on or on[c][0] != card or on[c][1] == edge), None)


def end_rooms(refs: Collection[Ref], plans: Iterable[PagePlan], flow: FlowGraph, blocks: Mapping[str, Block], options: Options) -> Rooms:
    """Per pair of columns side by side in `plans`, its gap's boxes at cut ends: (an arrow's fan or None, a tap of the fan there, the box) (R7340)."""
    attach = attachments(flow.columns, blocks)
    out: Rooms = {}
    for plan, fan in product(plans, flow.fans):
        for r, row in enumerate(plan.rows):
            held = [i for i, column in enumerate(row.columns) if any(a.column == column for a in fan.attached)]
            for c in cut_ends(refs, plan, (fan,), r) if held else ():
                own = held[-1] if c.right else held[0]
                if near := _beside(row, own, 1 if c.right else -1, attach, blocks):
                    pair = (row.columns[own], near) if c.right else (near, row.columns[own])
                    name = fan.id if c.key[1] == str(RefKind.ARROW) else None
                    out[pair] = (*out.get(pair, ()), *((name, a, _end_box(c, options)) for a in fan.attached if a.column == pair[not c.right]))
    return out


def lead_reserve(width: int, options: Options) -> int:
    """The `width` a row end keeps free plus the grid step the walk leaves clear of a footprint (R1362); the right end holds it as the left does."""
    return width + options.wiring_grid * bool(width)


def leg_ends(refs: Iterable[Ref], page: int) -> Iterator[tuple[PinRef, int, RefEnd]]:
    """Each end of the stub refs whose leg stands on `page`, with its pin and the row of the trunk end its leg leaves."""
    return (
        (e.pin, e.row, e)
        for r in refs
        if kind_of(r) is RefKind.STUB
        for e in r.ends
        if e.pin and e.row is not None and e.stand is StandClass.LEG and e.page == page
    )


def leg_box(pin: PinRef, options: Options) -> Box:
    """The box of a leg's marker: it stands facing S, boxed as a stub."""
    return marker_box_at(0, 0, options, options.marker_facing["S"], (pin, str(RefKind.STUB)))


def leg_rows(refs: Iterable[Ref], page: int) -> dict[PinRef, int]:
    """Each one-sided pin whose leg stands on `page`, with the row of the trunk end its leg leaves (ONE-SIDED-PIN)."""
    return {pin: row for pin, row, _ in leg_ends(refs, page)}


def leg_fit(options: Options, refs: Iterable[Ref], page: int) -> Options:
    """`options` with the box of each stub whose leg stands on `page` sized for the lines its ledger end holds: what a leg reads (R1598)."""
    fit = {
        (pin, str(RefKind.STUB)): marker_reach(views, options.wiring_grid)
        for pin, _, e in leg_ends(refs, page)
        if (views := stub_views(options.stub_lines, options.stub_table, pin, e.also, e.far))
    }
    return replace(options, marker_boxes=frozendict({**options.marker_boxes, **fit})) if fit else options


def arrow_rows(refs: Iterable[Ref], plans: Iterable[PagePlan], fans: Iterable[Fan]) -> ArrowEnds:
    """Each page, fan and row whose trunk stands a cut end at its right end, with each end's (pole, key) (R875)."""
    refs, fans = tuple(refs), tuple(fans)
    ats = {(e.page, f.id) for r in refs for f in fans if r.net in (f.id, *f.nets) for e in r.ends}
    return {
        (p.page, f.id, row): ends
        for p in plans
        for f in fans
        if (p.page, f.id) in ats
        for row in range(len(p.rows))
        if (ends := tuple((c.lead, (c.key[0], c.key[1])) for c in cut_ends(refs, p, (f,), row) if c.right and c.key[0] is not None))
    }


def arrow_sides(
    refs: Iterable[Ref], plans: Iterable[PagePlan], fans: Iterable[Fan]
) -> Mapping[tuple[int, str, int], tuple[frozenset[int], frozenset[int]]]:
    """Each page, fan and row with a cut end at either trunk end, with the (left, right) poles whose lane ends there (`arrow_poles`)."""
    refs, fans = tuple(refs), tuple(fans)
    ats = {(e.page, f.id) for r in refs for f in fans if r.net in (f.id, *f.nets) for e in r.ends}
    return {
        (p.page, f.id, row): poles
        for p in plans
        for f in fans
        if (p.page, f.id) in ats
        for row in range(len(p.rows))
        if any(poles := arrow_poles(f, refs, p, row))
    }


def leg_pins(fan: Fan, rows: Mapping[PinRef, int], row: int, column: str | None = None) -> tuple[tuple[int, PinRef], ...]:
    """Each one-sided pin of `fan` (of `column`, when given) that stands a leg at this row's trunk end, with its lane: one leg a pin (R1235)."""
    return tuple((a.pole, a.pin) for a in fan.attached if rows.get(a.pin) == row and column in (None, a.column))


def leg_depth(fan: Fan, rows: Mapping[PinRef, int], row: int, options: Options, arrow: int = 0) -> int:
    """The y a row holds under its trunk band: the tallest leg marker or the `arrow` room hung past the band, whichever is deeper (R1719).

    The marker and the arrow hang in the same space, so they combine as a max, never a sum.
    """
    heights = [leg_box(pin, options).h for _, pin in leg_pins(fan, rows, row)]
    return max(*heights, arrow_hang(fan.lanes, options.wiring_grid, arrow), 0)


def leg_unit(legs: Sequence[tuple[int, PinRef]], options: Options) -> int:
    """The x the legs of one trunk end take: each its marker width and one grid; the arrow steps out by it (R903)."""
    widths = [leg_box(pin, options).w for _, pin in legs]
    return (max(widths) + options.wiring_grid) * len(legs) if widths else 0


def leg_offsets(legs: Sequence[tuple[int, PinRef]], options: Options) -> dict[int, int]:
    """Per leg index, the x its start takes past `leg_cut`: (rank+1) units, the rank counted by (pole, index) (R1454)."""
    step = leg_unit(legs, options) // len(legs) if legs else 0
    return {j: (sum(1 for i, (q, _) in enumerate(legs) if (q, i) < (p, j)) + 1) * step for j, (p, _) in enumerate(legs)}


def leg_hull(trunk: Trunk, reach: int) -> int:
    """The x of the trunk end's last tap: the hull for a many-lane trunk, the arrow's step-out `reach` back for a one-lane one."""
    return trunk.x1 if is_bundle(trunk.lanes) else trunk.x1 - reach


def leg_step_out(hull: int, grid: int) -> int:
    """The common step-out of the lanes that stand legs: one `grid` past the trunk end's hull; the x every leg leaves from (BUNDLE-LANE-END)."""
    return hull + grid


def leg_cut(trunk: Trunk, legs: Sequence[tuple[int, PinRef]], reach: int, grid: int) -> int:
    """The one x every leg of a trunk end leaves from: the largest end of the lanes that stand legs, else the last tap (`leg_hull`).

    A lane that stands the arrow ends past the legs' room (BUNDLE-LEGS: the arrow's box after the last leg drop), so its end
    counts as the lanes' common step-out, one `grid` past the hull: the legs never leave from the arrow's own end.
    """
    hull = leg_hull(trunk, reach)
    ends = [min(e[1], leg_step_out(hull, grid)) for q, _ in legs if (e := trunk.lane_ends[q])] if is_bundle(trunk.lanes) else []
    return max(ends) if ends else hull


def leg_room(legs: Sequence[tuple[int, PinRef]], options: Options, *, arrowed: bool) -> int:
    """The x the legs of one trunk end take past its hull, from `leg_line`'s geometry (R1600).

    The legs stand past `leg_cut` by `leg_unit`: with an arrow, the cut is one grid past the hull and the arrow's own reserve covers
    the last box; without one, the last box overhangs its drop x.
    """
    boxes = [leg_box(pin, options) for _, pin in legs]
    return leg_unit(legs, options) + (options.wiring_grid if arrowed else max(b.x + b.w for b in boxes)) if boxes else 0


def row_legs(refs: Iterable[Ref], plan: PagePlan, fans: Iterable[Fan], r: int, options: Options) -> int:
    """The x the legs take beyond the right end of row r's trunks: the widest fan's `leg_room`, each leg at its ledger box (R903, R1600)."""
    rows, fit = leg_rows(refs, plan.page), leg_fit(options, refs, plan.page)
    held = ((f, legs) for f in fans if (legs := leg_pins(f, rows, r)))  # a fan with no leg takes no room: its cut ends are not read
    return max((leg_room(legs, fit, arrowed=bool(arrow_ends(refs, plan, (f,), r)[1])) for f, legs in held), default=0)


def column_legs(refs: Iterable[Ref], plan: PagePlan, fans: Iterable[Fan], at: tuple[int, str], options: Options) -> RowReserve:
    """The x each fan's legs take at column `at[1]` of row `at[0]`, and the widest last-leg overhang (R1618)."""
    rows, fit = leg_rows(refs, plan.page), leg_fit(options, refs, plan.page)
    found = [(f.id, legs, f) for f in fans if (legs := leg_pins(f, rows, *at))]
    units = tuple((fan, leg_unit(legs, fit)) for fan, legs, _ in found)
    rooms = (leg_room(legs, fit, arrowed=bool(arrow_ends(refs, plan, (f,), at[0])[1])) - dict(units)[fan] for fan, legs, f in found)
    return RowReserve(legs=units, tail=max(rooms, default=0))


def row_arrows(refs: Iterable[Ref], plan: PagePlan, blocks: Mapping[str, Block], fans: Iterable[Fan], at: tuple[int, Options]) -> tuple[int, int]:
    """The x the cut ends of row `at[0]` keep free: its own, and a fan's whose trunk in another row reaches a card of row r.

    An arrow stands at the end of its trunk's hull, so a card pin of this row is a tap of that trunk.
    """
    fans = tuple(fans)
    r, options = at
    left, right = end_widths(refs, plan, fans, r, options)
    cards = {blocks[b].anchor for b in plan.rows[r].blocks if blocks[b].holds_box}
    for fan in fans:
        ends = fan.attached
        if cards.isdisjoint(a.pin.sym for a in ends):
            continue
        for k, row in enumerate(plan.rows):
            if k != r and any(a.column in row.columns for a in ends):
                more = end_widths(refs, plan, (fan,), k, options)
                left, right = max(left, more[0]), max(right, more[1])
    return left, right


def annex_room(annexes: Iterable[Annex], anchor: str | None) -> int:
    """The G the annexes owned by `anchor` hold together: the one number row_size and the solved spans both read (R1129)."""
    return sum(a.size.h for a in annexes if a.owner == anchor) if anchor else 0


def block_reserves(cut: CutResult, annexes: Sequence[Annex], options: Options) -> dict[str | tuple[str, str], RowReserve]:
    """Each block's anchor to what its planned row keeps free; a non-card column's (anchor, column) to its own row's x (wrapping fans stay apart)."""
    blocks = {b.id: b for b in cut.blocks.blocks}
    columns = {c.id: c for c in cut.flow.columns}
    out: dict[str | tuple[str, str], RowReserve] = {}
    for plan in cut.spec.pages:
        for r, row in enumerate(plan.rows):
            left, right = row_arrows(cut.spec.reference_plan, plan, blocks, cut.flow.fans, (r, options))
            wide = lead_reserve(left, options) + lead_reserve(right, options)
            legs = row_legs(cut.spec.reference_plan, plan, cut.flow.fans, r, options)
            stubs = stub_room(cut.spec.reference_plan, plan, cut.flow.fans, r, options)
            dip = (
                trunk_room(
                    1,
                    options.wiring_grid,
                    arrow_hang(1, options.wiring_grid, arrow_room(cut.spec.reference_plan, plan, cut.flow.fans, cut.flow.fans, (r, options))),
                    pitch=options.wiring_grid,
                )[1]
                - options.wiring_grid
            )
            for b in row.blocks:
                blk, key = blocks[b], blocks[b].anchor or b
                out[key] = RowReserve(
                    wide + legs if blk.holds_box else 0, annex_room(annexes, blk.anchor) + max(0, stubs - blk.height_est) * blk.holds_box + dip
                )
                out |= (
                    {}
                    if blk.holds_box
                    else {
                        (key, c): replace(
                            column_legs(cut.spec.reference_plan, plan, cut.flow.fans, (r, c), options),
                            y=max(0, stubs - item_height(columns[c], options)) + dip,
                        )
                        for c in blk.columns
                        if c in row.columns
                    }
                )
    return out
