"""Stage 2 authored hints: order_pairs, a stable local move on the unit's list, then the sheets.

A hint name is a group, a symbol id or a card's
anchor box (`Hints`): never a block id, which is opaque (layout-0269, layout-0279).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from functools import reduce
from itertools import pairwise
from typing import TYPE_CHECKING

from .values import Finding

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

    from .blocks_members import Env
    from .flow_values import Block, Column, Stand
    from .values import Hints, Options, PlacementProblem

Names = Mapping[str, frozenset[str]]
Pair = tuple[tuple[str, ...], tuple[str, ...]]
_CARD = "a card with no circuit of its own stands beside the card it is wired to, last in its unit, or in its own place"
_ACTION = "order the group it stands beside, or remove the pair"


def block_names(block: Block, columns: Mapping[str, Column]) -> frozenset[str]:
    """What a hint may call a block: its group, its anchor box, or a symbol in its columns."""
    cells = (c.sym for col in block.columns for ln in columns[col].lanes for c in ln.cells)
    return frozenset(n for n in (block.group, block.anchor, *cells) if n)


def apply_hints(blocks: Sequence[Block], hints: Hints, env: Env) -> list[Block]:
    """The blocks after the order hints; the sheets are gathered later, on the cut's final block list (`gather_sheets`).

    A device or function pair moves blocks only inside one group, so a group's blocks stay together.
    """
    names = {b.id: block_names(b, env.columns) for b in blocks}
    items = [p for p in hints.item_pairs if len({b.group for b in blocks if names[b.id] & {*p[0], *p[1]}}) == 1]
    return order_pairs(blocks, [*(((a,), (b,)) for a, b in hints.order_pairs), *items], names)


def not_drawn(blocks: Sequence[Block], hints: Hints, columns: Mapping[str, Column]) -> Iterator[Finding]:
    """ORDER_NOT_DRAWN for each order pair the final block order does not show; no x is compared, a page holds several rows."""
    pairs = _authored(hints)
    names = [block_names(b, columns) for b in blocks] if pairs else []
    for before, after in pairs:
        if at := _undrawn(names, (before, after)):
            groups = {blocks[i].group for i in at}
            reached = reduce(lambda seen, _: {y for x, y in hints.order_pairs if x in groups | seen}, hints.order_pairs, set())
            two = "" if len(groups) == 1 or reached & groups else "they stand in two groups (order the groups), "
            why = f"one circuit holds both, {two}a sheet or another order says otherwise, or {_CARD} ({_ACTION})"
            text = f"fr.layout.order cannot draw the circuits of {before[0]} before those of {after[0]}: {why}"
            yield Finding("ORDER_NOT_DRAWN", text, subject=",".join((*before, *after)))


def unmet(blocks: Sequence[Block], hints: Hints, columns: Sequence[Column]) -> list[Pair]:
    """The authored pairs the blocks do not show in order."""
    names = [block_names(b, {c.id: c for c in columns}) for b in blocks] if (pairs := _authored(hints)) else []
    return [p for p in pairs if _undrawn(names, p)]


def _authored(hints: Hints) -> list[Pair]:
    return [*(((a,), (b,)) for a, b in hints.order_pairs), *hints.item_pairs]


def _undrawn(names: Sequence[frozenset[str]], pair: Pair) -> list[int]:
    """The positions of the pair's blocks when the order does not show its first side before its second."""
    a, b = ([i for i, n in enumerate(names) if n.intersection(side)] for side in pair)
    return [*a, *b] if a and b and max(a) >= min(b) else []


def sheet_of(block: Block, sheets: Sequence[tuple[str, ...]]) -> tuple[str, ...] | None:
    """The sheet that names the block's group, if any: the one membership the gathering and the cut read."""
    return next((sheet for sheet in sheets if block.group in sheet), None)


def gather_sheets(blocks: Sequence[Block], sheets: Sequence[tuple[str, ...]], columns: Sequence[Column], stands: Sequence[Stand] = ()) -> list[Block]:
    """Each sheet's blocks together at its first, a page break wherever the sheet changes (SHEET-HINT)."""
    # a block of repeats only (a NUL marks a repeat's id, `where_wired`) does not decide where its sheet stands (R7169)
    repeats = {col.id for col in columns if all("\x00" in cell.sym for lane in col.lanes for cell in lane.cells)}
    # a box that touches its mate is part of the mate's block: it takes its group, so its sheet (R7517)
    cards = {b.anchor: b for b in blocks if b.anchor}
    hosts = {s.box: cards[s.host] for s in stands if s.touch and s.host in cards}
    parts = [hosts.get(b.anchor or "", b) for b in blocks]
    blocks = [replace(b, group=part.group) for b, part in zip(blocks, parts, strict=True)]
    keys = [sheet_of(b, sheets) or i for i, b in enumerate(blocks)]
    runs: dict[object, list[Block]] = {
        k: [] for k, part in zip(keys, parts, strict=True) if isinstance(k, int) or not (part.columns and repeats.issuperset(part.columns))
    }
    for key, block in zip(keys, blocks, strict=True):
        runs.setdefault(key, []).append(block)
    out = [block for run in runs.values() for block in run]
    changed = {b.id for a, b in pairwise(out) if sheet_of(a, sheets) != sheet_of(b, sheets)}
    return [replace(b, forced_break_before=True) if b.id in changed else b for b in out]


def together_sets(problem: PlacementProblem, options: Options) -> tuple[tuple[str, frozenset[str]], ...]:
    """The symbol sets the cut keeps in one row: the unit frames (K1-BOX-SPLIT-ROW)."""
    return problem.hints.frames if options.outline else ()


def order_pairs(blocks: Sequence[Block], pairs: Sequence[Pair], names: Names) -> list[Block]:
    """While a pair (a before b) is violated, move b's blocks right after a's last block.

    The passes are bounded: a cycle across hints cannot settle (ORDER_HINT_CYCLE refuses it before layout).
    """
    out: list[Block] = list(blocks)
    for _ in range(len(pairs) * len(out) + 1):
        moved = False
        for pair in pairs:
            sides = _bad_sides(out, pair, names)
            if sides:
                out = _move_after(out, *sides)
                moved = True
        if not moved:
            break
    return out


def _bad_sides(blocks: Sequence[Block], pair: Pair, names: Names) -> tuple[list[int], list[int]] | None:
    """The positions of a's and b's blocks when some b block stands before the last a block."""
    a, b = ([i for i, x in enumerate(blocks) if names[x.id].intersection(side)] for side in pair)
    if not a or not b or set(a) & set(b) or min(b) > max(a):
        return None
    return a, b


def _move_after(blocks: Sequence[Block], a: Sequence[int], b: Sequence[int]) -> list[Block]:
    """The b blocks, in their order, right after the last a block."""
    moving = set(b)
    rest = [x for i, x in enumerate(blocks) if i not in moving]
    at = sum(1 for i in range(max(a) + 1) if i not in moving)
    return [*rest[:at], *(blocks[i] for i in b), *rest[at:]]


def spilled_first(blocks: Sequence[Block]) -> list[Block]:
    """The spilled blocks, the first of them starting a page and every authored break kept."""
    return [replace(b, forced_break_before=b.forced_break_before or i == 0) for i, b in enumerate(blocks)]
