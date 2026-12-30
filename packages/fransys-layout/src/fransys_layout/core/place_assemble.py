"""Stage 5, assemble: the solved x and y of a page become its Placed symbols, gaps and trunks."""

from __future__ import annotations

from dataclasses import replace
from itertools import pairwise
from typing import TYPE_CHECKING

from .arrow_reserve import arrow_rows, leg_fit, leg_rows
from .clearance import footprint_keeps
from .flow_values import Lane
from .geometry import (
    box_reach,
    cell_footprint,
    column_extent,
    ink_box,
    pin_xy,
    shift,
    view_of,
)
from .leg_lines import leg_feet, leg_lines
from .node_names import HIGH, LOW, box_node, box_y_node, col_node
from .order import sym_ranks
from .outputs import Gap, PagePlacement, PinXY, Placed, Trunk
from .pack import cell_node
from .pack_row import row_width
from .place_align import strip_runs
from .place_lanes import _hull, _marker_keeps, drawn_lane_ends, stand_of, taps_x
from .place_room import origins
from .place_span import solved_spans
from .place_trunk import box_pin_x, held_room, trunk_node
from .place_x import row_specs
from .values import Box

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence
    from collections.abc import Set as AbstractSet

    from .clearance import Keep
    from .flow_values import Cell, Fan
    from .pack import PlacedColumn
    from .place_env import PageEnv
    from .place_lanes import Taps
    from .sym_values import Sym


def _placed_cell(env: PageEnv, cell: Cell, ox: int, oy: int) -> Placed:
    """A cell's symbol with its origin at (ox, oy): body, footprint and pins all absolute."""
    sym = env.syms[cell.sym]
    view = view_of(sym, cell.orient)
    body = shift(view.body, ox, oy)
    fp = shift(cell_footprint(sym, cell), ox, oy)
    offsets = {p.id: pin_xy(sym, cell, p.id) for p in sym.pins}
    pins = tuple(PinXY(pin, ox + dx, oy + dy) for pin, (dx, dy) in offsets.items())
    return Placed(
        sym.id,
        env.plan.page,
        ox,
        oy,
        cell.orient,
        body,
        fp,
        pins,
        shift(ink_box(view), ox, oy),
        tuple(shift(t, ox, oy) for t in view.texts),
        shift(cell_footprint(sym, cell, bare=True), ox, oy),
    )


def _cells(env: PageEnv, x: Mapping[str, int], y: Mapping[str, int]) -> dict[str, Placed]:
    """Every cell once: a symbol spanning lanes stands where its first lane puts it."""
    origin = origins(env, x)
    out: dict[str, Placed] = {}
    for pc in env.pcs.values():
        for lane, cells in enumerate(pc.lanes):
            for i, cell in enumerate(cells):
                if cell.sym not in out:
                    out[cell.sym] = _placed_cell(env, cell, origin[cell.sym], y[cell_node(pc.id, lane, i)])
    return out


def _box_pins(env: PageEnv, box: str, edges: Mapping[str, str], x: Mapping[str, int], oy: int) -> tuple[PinXY, ...]:
    """Movable pins at their solved x on the edge they are used on; others at their offset."""
    sym = env.syms[box]
    edge_y = {"N": sym.body.y, "S": sym.body.y + sym.body.h}
    across = {p.mating: p.id for p in sym.pins if p.mating}  # a mating port stands across the body from its pin
    return tuple(PinXY(p.id, box_pin_x(env, x, box, across.get(p.id, p.id)), oy + edge_y.get(edges.get(p.id, ""), p.dy)) for p in sym.pins)


def _placed_box(env: PageEnv, box: str, edges: Mapping[str, str], x: Mapping[str, int], oy: int) -> Placed:
    """A box spans its solved left to right edge; its footprint grows with the body."""
    sym = env.syms[box]
    left, right = x[box_node(box, LOW)], x[box_node(box, HIGH)]
    body = Box(left, oy + sym.body.y, right - left, sym.body.h)
    lead, tail = box_reach(sym)
    fp = sym.footprint
    grown = Box(left - lead, oy + fp.y, right - left + lead + tail, fp.h)
    pins = _box_pins(env, box, edges, x, oy)
    ink = ink_box(sym.r0)
    keepout = Box(left + ink.x - sym.body.x, oy + ink.y, right - left + ink.w - sym.body.w, ink.h)
    bare = (sym.r0.bare or sym.r0).footprint
    texts = _box_texts(sym, pins, left - sym.body.x, oy)
    return Placed(box, env.plan.page, left - sym.body.x, oy, "R0", body, grown, pins, keepout, texts, replace(grown, y=oy + bare.y, h=bare.h))


def _box_texts(sym: Sym, pins: tuple[PinXY, ...], ox: int, oy: int) -> tuple[Box, ...]:
    """A box's strings at (ox, oy), each moved along with the N or S pin it stands right of, near that pin's edge (KI-1531)."""
    rides = [(p.dx, at.x - ox - p.dx, p.dy) for p, at in zip(sym.pins, pins, strict=True) if p.side in {"N", "S"}]
    beside = ([(x, d) for x, d, y in rides if x <= t.x and min(abs(t.y - y), abs(y - t.y - t.h)) < min(t.w, t.h)] for t in sym.r0.texts)
    return tuple(shift(t, ox + max(found, default=(0, 0))[1], oy) for t, found in zip(sym.r0.texts, beside, strict=True))


def _boxes(env: PageEnv, x: Mapping[str, int], y: Mapping[str, int]) -> dict[str, Placed]:
    out: dict[str, Placed] = {}
    for row in env.plan.rows:
        for b in (env.blocks[name] for name in row.blocks):
            if b.holds_box and b.anchor:
                oy = y[box_y_node(b.anchor)]
                out[b.anchor] = _placed_box(env, b.anchor, dict(b.pin_edges), x, oy)
    return out


def _extent(env: PageEnv, pc: PlacedColumn) -> tuple[int, int]:
    lanes = tuple(Lane(cells, off) for cells, off in zip(pc.lanes, pc.offsets, strict=True))
    return column_extent(env.syms, lanes)


def _row_bounds(y: Mapping[str, int], r: int) -> tuple[int, int]:
    return y[f"row:{r}"], y[f"foot:{r}"]


def _gaps(env: PageEnv, x: Mapping[str, int], y: Mapping[str, int]) -> tuple[Gap, ...]:
    """One gap per pair of neighbouring columns of a row, between their facing footprints."""
    out = []
    for r, row in enumerate(env.plan.rows):
        top, bottom = _row_bounds(y, r)
        ordered = sorted(row.columns, key=lambda c: x[col_node(c)])
        for k, (a, b) in enumerate(pairwise(ordered)):
            x0 = x[col_node(a)] + _extent(env, env.pcs[a])[1]
            x1 = x[col_node(b)] + _extent(env, env.pcs[b])[0]
            out.append(Gap(f"g:{env.plan.page}:{r}:{k}", env.plan.page, a, b, x0, x1, 0, top, bottom))
    return tuple(out)


_Ctx = tuple[
    "Sequence[Keep]",
    "Sequence[tuple[Fan, int, int, Taps]]",
    "Mapping[str, Placed]",
    "Mapping[str, int]",
    "Mapping[str, int]",
    "dict[int, tuple[Keep, ...]]",
]


def _trunk(env: PageEnv, ctx: _Ctx, at: int, drop: int) -> Trunk | None:
    """The trunk of the `at`th fan and row of `ctx` = (feet, tapped, placed, x, y, arrows), its arrow at or past x `drop`, clear of `arrows`."""
    feet, tapped, placed, x, y, arrows = ctx
    fan, r, ty, ts = tapped[at]
    if not (span := _hull([v for _, v, _ in ts])):
        return None
    others = [(f.id, t, c) for f, _, t, c in tapped if f is not fan]
    seen = (*feet, *(k for i, ks in arrows.items() if i != at for k in ks))
    pitch = env.pitches[fan.id]
    lanes = drawn_lane_ends(env, x, fan, r, stand_of(env, (ty, _row_bounds(y, r), pitch), seen, placed, others)._replace(drop=drop))
    arrows[at] = lanes.arrows
    x0, x1 = lanes.ends[0] if not fan.bundled and lanes.ends[0] else span
    return Trunk(
        fan.id,
        env.plan.page,
        ty,
        x0,
        x1,
        fan.lanes,
        r,
        lanes.ends,
        lanes.stood,
        room=held_room(fan, env, r),
        reach=lanes.reach,
        step=pitch,
    )


def _drops(env: PageEnv, trunks: Sequence[Trunk], feet: Sequence[Box]) -> dict[tuple[str, int], int]:
    """Per (fan, row) the x of its last placed leg drop: the legs placed first, as the router draws them (BUNDLE-LEGS)."""
    page, opts = env.plan.page, env.options
    around = (feet, arrow_rows(env.refs, [env.plan], env.flow.fans), env.problem.area)
    out: dict[tuple[str, int], int] = {}
    for (fan, row, _), line in leg_lines(trunks, env.fans, leg_rows(env.refs, page), leg_fit(opts, env.refs, page), around).items():
        out[fan, row] = max(out.get((fan, row), 0), line[1][0])
    return out


def _trunks(
    env: PageEnv, placed: Mapping[str, Placed], xy: tuple[Mapping[str, int], Mapping[str, int]], shown: Mapping[str, Placed], marks: Sequence[Keep]
) -> tuple[Trunk, ...]:
    """One trunk per fan and row it touches, from its leftmost to its rightmost attachment; `shown` holds the drawn footprints.

    The legs are placed on a first pass, clear of the footprints and the hangings (`marks`); a trunk whose last leg drop lies past its
    arrow's lane end is stood again at the drop.
    """
    x, y = xy
    feet = (*(k for s, p in shown.items() for k in footprint_keeps((("", s),), p.footprint)), *marks)
    rows = range(len(env.plan.rows))
    tapped = [(f, r, y[n], taps_x(env, x, f, r, placed)) for f in env.flow.fans for r in rows if (n := trunk_node(f.id, r)) in y]
    ctx = (feet, tapped, placed, x, y, {})
    out = [_trunk(env, ctx, i, 0) for i in range(len(tapped))]
    drops = _drops(env, [t for t in out if t], leg_feet(shown.values(), _hung(marks)))
    return tuple(t for i, t0 in enumerate(out) if (t := _stood(env, ctx, i, t0, drops.get((tapped[i][0].id, tapped[i][1]), 0))))


def _stood(env: PageEnv, ctx: _Ctx, at: int, trunk: Trunk | None, drop: int) -> Trunk | None:
    """`trunk` stood again at the leg `drop` x when its arrow's lane end lies short of it."""
    return _trunk(env, ctx, at, drop) if trunk and drop + env.options.wiring_grid > max((e[1] for e in trunk.lane_ends if e), default=0) else trunk


def _rows(env: PageEnv, placed: Mapping[str, Placed], y: Mapping[str, int]) -> tuple[tuple[int, int], ...]:
    """(height, need width) of each row: the row's span in y, and the width its packed graph needs (R2001).

    The need is `row_width` of the row's spec, with its lead, tail and leg reserves; positions carry the justified x.
    """
    out = []
    for r, spec in enumerate(row_specs(env)):
        syms = {c.sym for pc in env.pcs.values() if pc.row == r for ln in pc.lanes for c in ln}
        syms |= {env.blocks[b].anchor or "" for b in env.plan.rows[r].blocks if env.blocks[b].holds_box}
        top, bottom = _row_bounds(y, r)
        out.append((bottom - top, row_width(spec) if any(s in placed for s in syms) else 0))
    return tuple(out)


def assemble(
    env: PageEnv,
    x: Mapping[str, int],
    y: Mapping[str, int],
    dropped: AbstractSet[str | None] = frozenset(),
) -> PagePlacement:
    """The page's Placed symbols (by rank), gaps with no tracks yet, trunks, rows, strip runs (`dropped`: subjects of lost Aligns)."""
    placed = {**_cells(env, x, y), **_boxes(env, x, y)}
    shown = replace(env, syms=env.bare) if env.bare else env
    seen = {**_cells(shown, x, y), **_boxes(shown, x, y)}
    ranks = sym_ranks(env.problem)
    ordered = tuple(seen[k] for k in sorted(seen, key=lambda k: ranks[k]))
    bands = tuple(_row_bounds(y, r) for r in range(len(env.plan.rows)))
    marks = tuple(_marker_keeps(env, placed))
    trunks = _trunks(env, placed, (x, y), seen, marks)
    spans = solved_spans(env, placed, trunks, [t for t, _ in bands])
    return PagePlacement(
        env.plan.page, ordered, _gaps(env, x, y), trunks, _rows(env, placed, y), bands, spans, _hung(marks), strip_runs(env, dropped, placed)
    )


def _hung(marks: Iterable[Keep]) -> dict[str, tuple[Box, ...]]:
    """The hanging boxes by owner symbol: `PagePlacement.hangings` (layout-0547)."""
    hung: dict[str, tuple[Box, ...]] = {}
    for k in marks:
        hung[k.owner] = (*hung.get(k.owner, ()), k.box)
    return hung
