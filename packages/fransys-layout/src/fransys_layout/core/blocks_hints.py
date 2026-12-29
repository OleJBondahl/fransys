"""Stage 2 authored hints: order_pairs, a stable local move on the unit's list, then the sheets.

A hint name is a group, a symbol id or a card's
anchor box (`Hints`): never a block id, which is opaque (layout-0269, layout-0279).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from itertools import pairwise
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence

    from .blocks_members import Env
    from .flow_values import Block, Column
    from .values import Hints, Options, PlacementProblem

Names = Mapping[str, frozenset[str]]
Pair = tuple[str, str]


def block_names(block: Block, columns: Mapping[str, Column]) -> frozenset[str]:
    """What a hint may call a block: its group, its anchor box, or a symbol in its columns."""
    cells = (c.sym for col in block.columns for ln in columns[col].lanes for c in ln.cells)
    return frozenset(n for n in (block.group, block.anchor, *cells) if n)


def apply_hints(blocks: Sequence[Block], hints: Hints, env: Env) -> list[Block]:
    """The blocks after `order_pairs`; the sheets are gathered later, on the cut's final block list (`gather_sheets`)."""
    return order_pairs(blocks, hints.order_pairs, {b.id: block_names(b, env.columns) for b in blocks})


def sheet_of(block: Block, sheets: Sequence[tuple[str, ...]]) -> tuple[str, ...] | None:
    """The sheet that names the block's group, if any: the one membership the gathering and the cut read."""
    return next((sheet for sheet in sheets if block.group in sheet), None)


def gather_sheets(blocks: Sequence[Block], sheets: Sequence[tuple[str, ...]]) -> list[Block]:
    """Each sheet's blocks together at its first, a page break wherever the sheet changes (SHEET-HINT)."""
    runs: dict[object, list[Block]] = {}
    for i, block in enumerate(blocks):
        runs.setdefault(sheet_of(block, sheets) or i, []).append(block)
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
    a = [i for i, x in enumerate(blocks) if pair[0] in names[x.id]]
    b = [i for i, x in enumerate(blocks) if pair[1] in names[x.id]]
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
