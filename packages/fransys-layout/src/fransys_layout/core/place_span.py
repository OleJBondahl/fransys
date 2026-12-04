"""Stage 5, spans: the solved top and bottom of each column and block of a page (layout-0374).

One measure for the recut: the footprints the solve placed, the anchors' boxes and the solved
band of every trunk attached to a column in its row. A column is never its block's extent
(layout-0298), but its own trunks count. Plain values out; the recut reads them and names no kind.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from .arrow_reserve import annex_room
from .row_extent import held

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from .flow_values import Block
    from .outputs import Placed, Trunk
    from .place_env import PageEnv
    from .values import Options

Span = tuple[int, int]


def _hull(spans: Sequence[Span]) -> Span:
    return min(a for a, _ in spans), max(b for _, b in spans)


def _foot(p: Placed, options: Options) -> Span:
    """The G the row holds for a placed symbol: `held` of its footprint about its origin."""
    up, down = held(replace(p.footprint, y=p.footprint.y - p.y), options)
    return p.y - up, p.y + down


def _band(t: Trunk) -> Span:
    """The G the solve holds about a trunk line, as it holds it (R409)."""
    above, below = t.room
    return t.y - above, t.y + below


def _column_span(env: PageEnv, col: str, feet: Mapping[str, Span], mine: Sequence[Trunk]) -> Span | None:
    syms = {c.sym for lane in env.pcs[col].lanes for c in lane}
    own = [feet[s] for s in syms if s in feet]
    return _hull([*own, *(_band(t) for t in mine)]) if own else None


def _row_of(env: PageEnv, block: Block) -> int:
    rows = [env.pcs[c].row for c in block.columns if c in env.pcs]
    if rows:
        return rows[0]
    return next((r for r, row in enumerate(env.plan.rows) if block.id in row.blocks), 0)


def _fan_columns(env: PageEnv) -> dict[str, set[str]]:
    by_col: dict[str, set[str]] = {}
    for fan in env.flow.fans:
        for a in (*fan.drivers, *fan.legs):
            if a.column:
                by_col.setdefault(a.column, set()).add(fan.id)
    return by_col


def _off(span: Span, tops: Sequence[int], row: int) -> Span:
    """A span as offsets from the top of its own row."""
    top = tops[row] if row < len(tops) else 0
    return span[0] - top, span[1] - top


def _block_rows(env: PageEnv, block: Block) -> set[int]:
    return {env.pcs[c].row for c in block.columns if c in env.pcs} or {_row_of(env, block)}


def _held(env: PageEnv, block: Block, rel: Sequence[tuple[Trunk, Span]]) -> list[Span]:
    """The trunks of the block's row that join a pin of its anchor, to the line the solve keeps."""
    fans = {f.id for f in env.flow.fans if any(a.pin.sym == block.anchor for a in (*f.drivers, *f.legs))}
    row = _row_of(env, block)
    return [band for t, band in rel if block.anchor and t.row == row and t.fan in fans]


def _block_span(
    env: PageEnv,
    block: Block,
    columns: Mapping[str, Span],
    anchors: Mapping[str, Span],
    rel: Sequence[tuple[Trunk, Span]],
) -> Span | None:
    """The hull of the block's parts, each as offsets from its own row's top: as tall as its tallest row."""
    own = [columns[c] for c in block.columns if c in columns]
    if box := anchors.get(block.anchor or ""):
        room = annex_room(env.problem.annexes, block.anchor)
        own.append((box[0] - room, box[1] + room))
    if not own:
        return None
    rows = _block_rows(env, block)
    bands = [band for t, band in rel if block.fan == t.fan and t.row in rows]
    return _hull([*own, *bands, *_held(env, block, rel)])


def solved_spans(
    env: PageEnv,
    placed: Mapping[str, Placed],
    trunks: tuple[Trunk, ...],
    tops: Sequence[int] = (),
) -> dict[str, Span]:
    """Column id and block id to (top, bottom) in G from the solve, as offsets from the row top.

    A footprint holds the symbol's hangings (the fold), so the span holds them too.
    """
    by_col = _fan_columns(env)
    feet = {s: _foot(p, env.options) for s, p in placed.items()}
    columns = {}
    for c, pc in env.pcs.items():
        mine = [t for t in trunks if t.row == pc.row and t.fan in by_col.get(c, ())]
        if span := _column_span(env, c, feet, mine):
            columns[c] = _off(span, tops, pc.row)
    rel = [(t, _off(_band(t), tops, t.row)) for t in trunks]
    anchors = {b.anchor: _off(feet[b.anchor], tops, _row_of(env, b)) for b in env.blocks.values() if b.anchor in feet}
    blocks = {b.id: _block_span(env, b, columns, anchors, rel) for b in env.blocks.values()}
    return {**columns, **{k: v for k, v in blocks.items() if v}}
