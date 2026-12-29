"""Stage 7, widen: gaps take the tracks the router used, and the cut runs again (layout-0298).

The reserve of a gap is the wanted demand, the extent of a block is its solved span (layout-0374);
`widen` cuts again once with both, places, marks the references and routes around their boxes.
"""

from __future__ import annotations

from dataclasses import replace
from itertools import count
from typing import TYPE_CHECKING

from .arrow_reserve import block_reserves, keep_legs
from .blocks import assign_blocks
from .cut import cut_pages
from .cut_costs import with_wires
from .cut_measured import Measured, placed_rows
from .errors import CoreError
from .geometry import page_room
from .order import order_blocks
from .place import place_pages
from .route_labels import roomed
from .route_loop import Round, route_round
from .row_measure import page_rows
from .row_names import row_devices
from .topology import build_flow
from .values import Finding, g_text
from .widen_rounds import asked_of, digits_of, floored, in_symbol_width, settled, tagged_by, unspent

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from .arrow_reserve import RowReserve
    from .flow_values import BlockList, CutResult, FlowGraph
    from .order_bare import HostKey
    from .outputs import Demand, PagePlacement, Placements, Routes, RowMeasure
    from .values import Options, PlacementProblem

# What a lone block shares with its host, in order (R5176).
HOST_KEYS: tuple[HostKey, ...] = ("row_group", "net")


def reserves_of(placement: Placements, routes: Routes) -> Mapping[tuple[str, str], int]:
    """Per column pair, the tracks its gap must hold: the larger of its tracks and the demand.

    The key is (Gap.left, Gap.right), never read from the gap id. Only pairs holding more than
    one track are listed; `RowSpec.reserves` turns each into grids.
    """
    demand = {d.gap: d.tracks for page in routes.pages for d in page.demand}
    out: dict[tuple[str, str], int] = {}
    for page in placement.pages:
        for gap in page.gaps:
            tracks = max(gap.tracks, demand.get(gap.id, 0))
            if tracks > 1:
                out[(gap.left, gap.right)] = tracks
    return out


def measured_of(cut: CutResult, placement: Placements, routes: Routes, problem: PlacementProblem, options: Options) -> Measured:
    """The reserves, and the solved span of each block and of each column (layout-0374)."""
    return _spans_of(Measured(reserves_of(placement, routes)), cut, placement, (problem, options))


def _spans_of(measured: Measured, cut: CutResult, placement: Placements, env: tuple[PlacementProblem, Options]) -> Measured:
    """The measure with the spans and the row reserves of this cut and placement, its gap reserves kept.

    Read off `PagePlacement.spans` alone: a column keeps its own span and the wires round it
    (as `item_height` counts), never its block's.
    """
    problem, options = env
    blocks = {b.id for b in cut.blocks.blocks}
    columns = {c.id for c in cut.flow.columns}
    heights: dict[str, int] = {}
    own: dict[str, int] = {}
    rises: dict[str, tuple[int, int]] = {}
    stood = {key: n for n, row in enumerate((row for plan in cut.spec.pages for row in plan.rows), 1) for key in (*row.columns, *row.blocks)}
    for page in placement.pages:
        for key, (top, bottom) in page.spans.items():
            if key in blocks:
                heights[key] = max(heights.get(key, 0), bottom - top)
                rises[key] = (stood.get(key, 0), top)
            if key in columns:
                own[key] = max(own.get(key, 0), with_wires(bottom - top, options))
                rises[key] = (stood.get(key, 0), top)
    arrows = keep_legs(measured.arrows, block_reserves(cut, problem.annexes, options))
    return Measured(measured.reserves, heights, own, rises, arrows, placed_rows(measured.rows, cut, placement))


def _grew(placement: Placements, routes: Routes) -> bool:
    """True when some gap is wanted wider than the tracks it holds (at least one), a blocked label's need included."""
    held = {g.id: max(g.tracks, 1) for page in placement.pages for g in page.gaps}
    return any(d.tracks > held.get(d.gap, 1) for page in routes.pages for d in (*page.demand, *page.needs))


def _counted(placement: Placements, reserves: Mapping[tuple[str, str], int]) -> Placements:
    """The placement with each gap's `tracks` set to what it now holds: its reserve, else one."""
    pages = tuple(replace(pg, gaps=tuple(replace(g, tracks=reserves.get((g.left, g.right), 1)) for g in pg.gaps)) for pg in placement.pages)
    return replace(placement, pages=pages)


def _over(page: PagePlacement, room_w: int, room_h: int) -> tuple[int, int]:
    """How far the page passes the room, in width and in height (both at most 0 when it fits)."""
    wide = max((w for _, w in page.rows), default=0) - room_w
    tops, bottoms = [t for t, _ in page.bands], [b for _, b in page.bands]
    return wide, (max(bottoms) - min(tops) if page.bands else 0) - room_h


def _culprit(rows: Sequence[RowMeasure], *, tall: bool) -> int | None:
    """The page's row of the tallest `row_term` reach (the value `Drawing.rows` carries), or the widest row: the row a PAGE_OVERFLOW fix names."""
    return max((m.reach if tall else m.width, m.row) for m in rows)[1] if rows else None


def overflows(placement: Placements, cut: CutResult, problem: PlacementProblem, options: Options) -> tuple[Finding, ...]:
    """PAGE_OVERFLOW, the one home of the verdict: each page, in page order, whose rows or bands pass the page less margin."""
    room = page_room(problem.area, options)
    blocks = {b.id: b for b in cut.blocks.blocks}
    columns = {c.id: c for c in cut.flow.columns}
    out = []
    for page, plan in zip(placement.pages, cut.spec.pages, strict=True):
        wide, tall = _over(page, room.w, room.h)
        if wide > 0 or tall > 0:
            rows = page_rows(page, plan, (blocks, columns, block_reserves(cut, problem.annexes, options)))
            row = _culprit(rows, tall=tall > 0)
            by = f"{g_text(max(wide, 0))} G wide and {g_text(max(tall, 0))} G high"
            msg = f"the page is over by {by}"
            devices = () if row is None else row_devices(plan, row, blocks, columns)
            out.append(
                Finding("PAGE_OVERFLOW", msg, page.page, None if row is None else plan.rows[row].blocks[0], problem.unit or None, row, devices)
            )
    return tuple(out)


def _excess(placement: Placements, problem: PlacementProblem, options: Options) -> tuple[int, int]:
    """The most any page passes the room in height and in width, each else 0: the verdict `overflows` reads (R1876)."""
    room = page_room(problem.area, options)
    over = [_over(pg, room.w, room.h) for pg in placement.pages]
    return max((max(h, 0) for _, h in over), default=0), max((max(w, 0) for w, _ in over), default=0)


def _attempt(
    lists: BlockList,
    flow: FlowGraph,
    env: tuple[PlacementProblem, Options, Measured],
    lanes: int,
) -> tuple[CutResult, Placements]:
    """The cut with `lanes` more bottom headroom lanes than the options, placed with the options."""
    problem, options, measured = env
    less = replace(options, bottom_headroom_lanes=options.bottom_headroom_lanes + lanes)
    cut = cut_pages(lists, flow, problem, less, measured)
    return cut, _counted(place_pages(cut, problem, options, measured.reserves), measured.reserves)


def _lanes(lanes: int, excess: int, fresh: Measured, problem: PlacementProblem, options: Options) -> int:
    """The headroom lanes for the next cut, never past the cap (R460).

    Never so many that the page falls under the tallest block that fits the page alone.
    """
    room = _room(problem, options)
    tallest = max((h for h in fresh.heights.values() if h <= room), default=0)
    want = lanes + -(-excess // options.wiring_grid)
    cap = max(lanes, (room - tallest) // options.wiring_grid)
    return min(want, cap)


def _room(problem: PlacementProblem, options: Options) -> int:
    """The page height a cut may fill: the area less the headroom."""
    return problem.area.h - options.page_headroom


def _keep(
    best: tuple[tuple[int, int], CutResult, Placements] | None, excess: tuple[int, int], cut: CutResult, placed: Placements
) -> tuple[tuple[int, int], CutResult, Placements]:
    """The attempt with the least excess in height and width, the latest among equals (R1714, R1876 i): a bounded loop's last iterate may be worse."""
    return (excess, cut, placed) if best is None or sum(excess) <= sum(best[0]) else best


def _stalled(excess: tuple[int, int], best: tuple[tuple[int, int], CutResult, Placements] | None) -> bool:
    """Whether a width-only attempt leaves the width excess no lower than the best so far: more cuts of it are no progress (R4243)."""
    return best is not None and not excess[0] and excess[1] >= best[0][1]


def _again(
    lists: BlockList,
    flow: FlowGraph,
    env: tuple[PlacementProblem, Options, Measured],
    state: tuple[int, list[CutResult], int],
) -> tuple[CutResult, Placements, int] | None:
    """The next cut at the same lanes; only its repeat of a cut seen at these lanes takes more, to the cap of `_lanes`.

    None where no lane can be added or no page height is left to cut into: the page stays over, PAGE_OVERFLOW names it.
    """
    problem, options, measured = env
    lanes, seen, excess = state
    cut, placed = _attempt(lists, flow, env, lanes)
    if cut in seen:
        more = _lanes(lanes, excess, measured, problem, options)
        if more == lanes or _room(problem, options) - more * options.wiring_grid <= 0:
            return None
        lanes = more
        seen.clear()
        cut, placed = _attempt(lists, flow, env, lanes)
    seen.append(cut)
    return cut, placed, lanes


def _recut(
    lists: BlockList,
    flow: FlowGraph,
    problem: PlacementProblem,
    options: Options,
    measured: Measured,
) -> tuple[CutResult, Placements]:
    """Cut and place with the measures, then cut again with the fresh measure until the page fits, `_again` ends or `recut_limit` attempts are made.

    A width-only attempt that lowers no width excess below the best so far ends it (`_stalled`). Past the cap the least-excess attempt stands
    (R1714) and the caller raises PAGE_OVERFLOW as at any other end (R4238, R4239).
    """
    cut, placed = _attempt(lists, flow, (problem, options, measured), 0)
    lanes, best, seen, left = 0, None, [cut], options.recut_limit - 1
    while True:
        excess = _excess(placed, problem, options)
        stalled = _stalled(excess, best)
        best = _keep(best, excess, cut, placed)
        if not any(excess) or stalled or not left:
            break
        measured = _spans_of(measured, cut, placed, (problem, options))
        step = _again(lists, flow, (problem, options, measured), (lanes, seen, excess[0]))
        if step is None:
            break
        cut, placed, lanes = step
        left -= 1
    return best[1], best[2]


def _widen_to(
    cut: CutResult, placement: Placements, routes: Routes, env: tuple[PlacementProblem, Options, Mapping[str | tuple[str, str], RowReserve]]
) -> tuple[CutResult, Placements]:
    """The re-cut with the measures of `routes`."""
    problem, options, held = env
    measured = measured_of(cut, placement, routes, problem, options)
    measured = replace(measured, arrows=keep_legs(held, measured.arrows))
    flow = build_flow(problem, options)
    lists = order_blocks(assign_blocks(flow, problem, options, measured.arrows), flow, options, problem.symbols, HOST_KEYS)
    return _recut(lists, flow, problem, options, measured)


def _widened(
    cut: CutResult,
    placement: Placements,
    routes: Routes,
    env: tuple[PlacementProblem, Options, Mapping[str | tuple[str, str], RowReserve]],
) -> tuple[CutResult, Placements, tuple[Finding, ...]]:
    """The re-cut, a blocked label's gap widened first (T6); a page that then no longer fits, or a row no pitch can hold, is cut without it.

    The label then stays blocked, a LABEL_NO_ROOM finding naming it: a label never costs the page its fit.
    """
    problem, options, _ = env
    if any(p.needs for p in routes.pages):
        try:
            tried = _widen_to(cut, placement, floored(routes), env)
        except CoreError:
            tried = None
        if tried and not overflows(tried[1], tried[0], problem, options):
            return (*tried, ())
    cut2, placement2 = _widen_to(cut, placement, routes, env)
    return cut2, placement2, overflows(placement2, cut2, problem, options)


def _marker_room(
    problem: PlacementProblem, asks: Sequence[Demand], given: Mapping[tuple[str, str], Demand], options: Options
) -> tuple[PlacementProblem, list[Demand], dict[tuple[str, str], Demand]]:
    """The problem with the room the markers ask for, those asks and the grants so far.

    Last resort before a quiet pass settles the loop (layout-0559, KI-1004). Kept, measured (R5371): a marker standing
    blocked in its page is no unplaced ask, so the next-round obstacle path cannot move its keepouts; only `roomed` can.
    """
    asked, given = asked_of(asks, given)
    return roomed(problem, asked, options.wiring_grid, options.outline), asked, given


def widen(
    cut: CutResult,
    placement: Placements,
    rnd: Round,
    problem: PlacementProblem,
    options: Options,
) -> tuple[CutResult, Placements, Round, PlacementProblem, tuple[Finding, ...], int]:
    """Widen until a pass grants nothing new and no page is over: cut again with the measures, place, re-mark, route.

    Each pass hands its lost links to the cut as `Net.tagged` (layout-0508); grants only grow, so the loop ends (R1967).
    A quiet pass over a page runs once more (layout-0661). A one-page set with nothing to grow, not over and no loss at the start comes back as it is.
    """
    over: tuple[Finding, ...] = ()
    held: dict[str | tuple[str, str], RowReserve] = {}
    roomed_for: dict[tuple[str, str], Demand] = {}
    # risen, kept as `CoreLayout.rise`: the digits past one of the page number the annexes were laid for, 0 `annexes`, else `wider[rise - 1]`
    risen, tried = 0, {}
    for i in count():
        problem, risen, rose = digits_of(placement, problem, risen)
        tried, needs = unspent(tried, rnd.routes, options)
        asked, roomed_for = asked_of(in_symbol_width(needs, placement, problem), roomed_for)
        problem2 = roomed(tagged_by(problem, rnd.lost, rnd.apart, rnd.legless), asked, options.wiring_grid, options.outline)
        marker_only = problem2 is problem and not rose and (i > 0 or not _grew(placement, rnd.routes))
        if marker_only:
            problem2, asked, roomed_for = _marker_room(problem, rnd.asks, roomed_for, options)
        if (
            i == 0
            and len(cut.spec.pages) == 1
            and problem2 is problem
            and not rose
            and not _grew(placement, rnd.routes)
            and not overflows(placement, cut, problem, options)
        ):
            return cut, _counted(placement, reserves_of(placement, rnd.routes)), rnd, problem, (), risen
        if settled(i, options, asked, quiet=problem2 is problem and not rose and not over):
            break
        held = keep_legs(held, block_reserves(cut, problem.annexes, options))
        grown = _widened(cut, placement, rnd.routes, (problem2, options, held))
        if grown[2] and (over and problem2 is problem and not rose):
            break  # the marker stays unplaced where no page can hold its room, or a page over stays over after one more pass: the finding stands
        cut, placement, over = grown
        problem, rnd = problem2, route_round(cut, placement, problem2, options)
    return cut, placement, rnd, problem, over, risen
