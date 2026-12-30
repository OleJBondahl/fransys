"""Stage 4, the cut: rows are lines and pages paragraphs, by a two-level dynamic program.

Exact for the block order it is given. A row's width is `cut_pack`'s (the width `row_width` gives
it); its height is an estimate. No page is
under `min_fill` unless it is last or ends at a forced break; a page cut through a two-pin net is
P2. Nothing is refused: one item, or one whole block but a wide fan, is a row however wide, a
page's first row however tall (layout-0280); a fan wider alone than the page wraps at a column
(layout-0309). `min_fill` ranks before cost: the cut with the fewest thin pages wins, so a page that
no cut can fill is kept thin and reported, and no other page gives its fill up.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from itertools import groupby
from typing import TYPE_CHECKING

from .arrow_reserve import lead_reserve, legs_x, reserve, reserve_x, reserve_y
from .cut_costs import cut_cost
from .cut_ends import rows_of
from .cut_measured import row_key
from .values import Finding

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

    from .arrow_reserve import RowReserve
    from .cut_costs import Boundary, Item
    from .cut_measured import RowKey
    from .flow_values import Block
    from .values import Options


@dataclass(frozen=True, slots=True)
class Prices:
    """Every cost of one Cut as an exact integer: the cost times `scale`, so equal splits tie with no tolerance (R1685).

    A float is a dyadic fraction, so one scale (the widest denominator times the page area squared, which
    the fill term's square needs) makes each weight and each cut cost an integer, once per Cut.
    """

    row: int
    page: int
    fill: int
    row_cut: tuple[int, ...]
    page_cut: tuple[int, ...]


def prices(cut: Cut) -> Prices:
    """The Cut's weights and boundary costs as integers over one scale."""
    options = cut.options
    cuts = [(cut_cost(b, options, page=False), cut_cost(b, options, page=True)) for b in cut.bounds]
    ratios = [x.as_integer_ratio() for x in (options.w_row, options.w_p, options.w_f, *(c for pair in cuts for c in pair))]
    scale = max(d for _, d in ratios) * (cut.page_w * cut.page_h) ** 2
    row, page, fill, *flat = (n * scale // d for n, d in ratios)
    return Prices(row, page, fill, tuple(flat[0::2]), tuple(flat[1::2]))


@dataclass(frozen=True, slots=True)
class Cut:
    """What the DP reads about one unit: its items, boundaries, blocks and the page."""

    seq: Sequence[Item]
    bounds: Sequence[Boundary]
    by_id: Mapping[str, Block]
    page_w: int
    page_h: int
    options: Options
    arrows: Mapping[str | tuple[str, str], RowReserve] = field(default_factory=dict)
    """Measured.arrows: a card's anchor to the arrow width its row kept free in the round before."""
    rows: Mapping[RowKey, tuple[int, int]] = field(default_factory=dict)
    """Measured.rows: a window to the (need width, band height) placement gave it: `row_size` reads it before any estimate."""
    widths: Mapping[str, int] = field(default_factory=dict)
    """`block_widths`: a fan or column block's id to its row width, which `wraps` reads."""
    apart: Sequence[frozenset[int]] = ()
    """`Hints.apart` as positions: the items that hold a symbol or a repeat of it."""
    prices: Prices = field(init=False, repr=False, compare=False)
    loose: tuple[bool, ...] = field(init=False, repr=False, compare=False)  # `loose_runs`

    def __post_init__(self) -> None:
        object.__setattr__(self, "prices", prices(self))
        object.__setattr__(self, "loose", loose_runs(self))


@dataclass(frozen=True, slots=True)
class RowState:
    """Rows covering a prefix of a page: cost so far, height used, area filled, last row start."""

    cost: int
    height: int
    area: int
    start: int
    prev: RowState | None


Plan = list[tuple[int, int, RowState]]


def wide_room(page_w: int, options: Options) -> int:
    """The width a keep-whole fan or column may have: the page less the arrow reserve at each row end (layout-0464)."""
    return page_w - 2 * reserve(1, options)


def wraps(block: Block, width: int, page_w: int, options: Options) -> bool:
    """True for a fan or column block of `width` (`block_widths`) wider alone than `wide_room`: it wraps at a column (layout-0309, layout-0464)."""
    return (block.fan is not None or block.kind == "column") and width > wide_room(page_w, options)


def wide_fan(cut: Cut, block: str) -> bool:
    """`wraps` for the block of this id in the cut."""
    return wraps(cut.by_id[block], cut.widths.get(block, 0), cut.page_w, cut.options)


def loose_runs(cut: Cut) -> tuple[bool, ...]:
    """Per item: in a wide fan, or in a run of one together set wider than `wide_room` or taller than the page (K1-BOX-SPLIT-ROW)."""
    seq, out = cut.seq, [wide_fan(cut, it.block) for it in cut.seq]
    for key, run in groupby(range(len(seq)), lambda q: None if seq[q].whole else seq[q].together_key):
        at = list(run)
        if key is not None and len(at) > 1:
            w, h = row_size(cut, at[0], at[-1])
            if w > wide_room(cut.page_w, cut.options) or h > cut.page_h:
                out[at[0] : at[-1] + 1] = [True] * len(at)
    return tuple(out)


def splits_block(cut: Cut, i: int, j: int) -> bool:
    """True when items i..j cut through a run of one `Item.together` key at either end; a loose run may be cut."""
    seq = cut.seq
    left = i > 0 and seq[i].together is not None and seq[i - 1].together == seq[i].together
    right = j + 1 < len(seq) and seq[j].together is not None and seq[j + 1].together == seq[j].together
    return (left or right) and not cut.loose[i]


def mixes_tiers(cut: Cut, i: int, j: int) -> bool:
    """True when one row would hold items of two tiers, or hung boxes of two hosts (BOX-BY-ITS-PINS), or a card outside a touching run."""
    return len({(it.tier, it.host if it.tier and not it.run else None, it.run) for it in cut.seq[i : j + 1]}) > 1


def row_size(cut: Cut, i: int, j: int) -> tuple[int, int]:
    """Width and height of items i..j in one row: the placed record of that window, else the pack modules' width and an estimated height."""
    seq = cut.seq
    if cut.rows and (placed := cut.rows.get(row_key(seq[i : j + 1]))):
        return placed
    spans: list[tuple[int, int, int]] = []
    seen: set[str] = set()
    for item in seq[i : j + 1]:
        if not item.whole:
            spans.append(
                (item.row, item.rise, item.rise + item.height + reserve_y(cut.arrows, cut.by_id[item.block].anchor or item.block, item.column))
            )
        elif item.block not in seen:
            seen.add(item.block)
            b = cut.by_id[item.block]
            spans.append(
                (
                    b.row,
                    b.rise,
                    b.rise
                    + (_piece_height(cut, b, seq[i : j + 1]) if wide_fan(cut, item.block) else b.height_est)
                    + (cut.arrows[b.anchor].y if b.anchor is not None and b.anchor in cut.arrows else 0),
                )
            )
    height = max((max(b for r, _, b in spans if r == row) - min(a for r, a, _ in spans if r == row) for row in {r for r, _, _ in spans}), default=0)
    lead = lead_reserve(reserve(cut.bounds[i - 1].arrows if i > 0 else 0, cut.options), cut.options)
    tail = lead_reserve(reserve(cut.bounds[j].arrows if j < len(cut.bounds) else 0, cut.options), cut.options)
    taps = max(0, _cards_x(cut, i, j) - lead - tail, _legs_x(cut, i, j))  # card taps the cut ends do not count; legs do
    return seq[j].at - seq[i].at + seq[i].lead + seq[j].tail + lead + tail + taps + _rooms_x(cut, i, j), height


def _piece_height(cut: Cut, block: Block, window: Sequence[Item]) -> int:
    """A wrapped fan's row is as tall as its tallest column in the row, plus what the block holds beyond its columns."""
    every = [it.height for it in cut.seq if it.block == block.id]
    return max(it.height for it in window if it.block == block.id) + max(0, block.height_est - max(every))


def _cards_x(cut: Cut, i: int, j: int) -> int:
    """The x the card rows of whole items i..j kept free in the round before."""
    return max((reserve_x(cut.arrows, cut.by_id[it.block].anchor or it.block, it.column) for it in cut.seq[i : j + 1] if it.whole), default=0)


def _legs_x(cut: Cut, i: int, j: int) -> int:
    """The x the legs of items i..j take in one row: the widest block's `legs_x` (R1618)."""
    cols: dict[str, list[str]] = {}
    for it in cut.seq[i : j + 1]:
        cols.setdefault(cut.by_id[it.block].anchor or it.block, []).append(it.column)
    return max((legs_x(cut.arrows, b, cs) for b, cs in cols.items()), default=0)


def _rooms_x(cut: Cut, i: int, j: int) -> int:
    """The x the cut-end boxes inside the row i..j take past its pack: an arrow's only where the row cuts its fan (R7340)."""
    crossed = {None, *(f for b in (*cut.bounds[max(i - 1, 0) : i], *cut.bounds[j : j + 1]) for f in b.fans)}
    return sum(max((x for fan, x in it.rooms if fan in crossed), default=0) for it in cut.seq[i + 1 : j + 1])


def _unbreakable(cut: Cut, i: int, j: int) -> bool:
    """One item, or the items of one `Item.together` key the cut may not break: a row however wide (layout-0280)."""
    first = cut.seq[i]
    same = first.together is not None and all(it.together == first.together for it in cut.seq[i : j + 1])
    return i == j or (same and not cut.loose[i])


def row_sizes(cut: Cut) -> list[list[tuple[int, int] | None]]:
    """Per end j, `row_size` of the rows s..j for s = j down, once each, up to the first one too wide to break (BS1).

    None where no page may take the row (`splits_block`, `mixes_tiers`): asked once, for every page start.
    """
    out: list[list[tuple[int, int] | None]] = []
    for j in range(len(cut.seq)):
        fits: list[tuple[int, int] | None] = []
        for s in range(j, -1, -1):
            fit = row_size(cut, s, j)
            if fit[0] > cut.page_w and not _unbreakable(cut, s, j):
                break
            fits.append(None if splits_block(cut, s, j) or mixes_tiers(cut, s, j) else fit)
        out.append(fits)
    return out


def rows(cut: Cut, i: int, sizes: Sequence[Sequence[tuple[int, int] | None]]) -> list[dict[int, RowState]]:
    """For page start i: the best row states for every end j, keyed by height used; `sizes` is `row_sizes`."""
    states: list[dict[int, RowState]] = [{} for _ in cut.seq]
    base = RowState(0, 0, 0, i, None)
    for j in range(i, len(cut.seq)):
        ending = (([base] if s == i else states[s - 1].values(), s, fit) for s, fit in zip(range(j, i - 1, -1), sizes[j], strict=False) if fit)
        states[j] = _by_height(cut, j, ending)
    return states


def _by_height(cut: Cut, j: int, ending: Iterable[tuple[Iterable[RowState], int, tuple[int, int]]]) -> dict[int, RowState]:
    """Per height used, the cheapest of each row s..j after each of its `prevs` (the first found wins a tie).

    A page's first row may overflow its height only when it is unbreakable (layout-0569).
    """
    found: dict[int, RowState] = {}
    page_h, gap, row_w, row_cut = cut.page_h, cut.options.row_gap, cut.prices.row, cut.prices.row_cut
    for prevs, s, (width, height) in ending:
        for prev in prevs:  # the cut's hottest loop: a state is built only where it is kept
            below = prev.height
            total = below + height + gap if below else height
            if total > page_h and (below or not _unbreakable(cut, s, j)):
                continue
            cost = prev.cost + row_w + (row_cut[s - 1] if below else 0)
            if (held := found.get(total)) is None or held.cost > cost:
                found[total] = RowState(cost, total, prev.area + width * height, s, prev if below else None)
    return found


def fill(state: RowState, cut: Cut) -> float:
    """The share of the page's area its rows fill: the one number min_fill and findings read."""
    return state.area / (cut.page_w * cut.page_h)


def _best_state(states: Mapping[int, RowState], cut: Cut, *, last: bool) -> tuple[Cost, RowState] | None:
    """The state of fewest thin pages (0 or 1: this page), then least cost."""
    chosen: tuple[Cost, RowState] | None = None
    for st in states.values():
        thin = int(fill(st, cut) < cut.options.min_fill and not last)
        cost = st.cost + (0 if last else cut.prices.fill * (cut.page_w * cut.page_h - st.area) ** 2 // (cut.page_w * cut.page_h) ** 2)
        if chosen is None or (thin, cost) < chosen[0]:
            chosen = ((thin, cost), st)
    return chosen and (chosen[0], replace(chosen[1], cost=chosen[0][1]))


Cost = tuple[int, int]
"""A cut's cost: its thin pages, then its weights; compared in this order, so thin pages are never traded for cost."""
Best = list[tuple[Cost, int, RowState | None]]


def kept_spans(cut: Cut, sizes: Sequence[Sequence[tuple[int, int] | None]]) -> list[range]:
    """The page ends no cut may take: inside each sheet, and each host with its hung boxes, one page holds (SHEET-HINT).

    Overlapping spans merge while one page holds the merge; else the later one is loose, sheets before hosts.
    """
    spans = [[q for q, it in enumerate(cut.seq) if it.sheet == s] for s in dict.fromkeys(it.sheet for it in cut.seq if it.sheet)]
    spans += [[q for q, it in enumerate(cut.seq) if it.host == h] for h in dict.fromkeys(it.host for it in cut.seq if it.host)]
    out: list[range] = []
    for a in spans:
        over = [o for o in out if a[0] < o.stop and o.start < a[-1]]
        lo, hi = min([a[0], *(o.start for o in over)]), max([a[-1], *(o.stop for o in over)])
        if not any(it.forced_break_before for it in cut.seq[lo + 1 : hi + 1]) and rows(cut, lo, sizes)[hi]:
            out = [*(o for o in out if o not in over), range(lo, hi)]
    return out


def _relax(best: Best, i: int, states: Sequence[Mapping[int, RowState]], cut: Cut, kept: Sequence[range] = ()) -> None:
    n = len(cut.seq)
    forced = {b for b in range(n - 1) if cut.seq[b + 1].forced_break_before}
    cost_in = cut.prices.page_cut[i - 1] if i > 0 else 0
    for k in range(i, n):
        if (k - 1 in forced and k > i) or any(sum(i <= q <= k for q in held) > 1 for held in cut.apart):
            break
        found = _best_state(states[k], cut, last=k == n - 1 or k in forced)
        if found is None or any(k in span for span in kept):
            continue
        (thin, state_cost), state = found
        total = (best[i][0][0] + thin, best[i][0][1] + state_cost + cut.prices.page + cost_in)
        if total <= best[k + 1][0]:  # a tie goes to the later start, so the earlier page takes more rows: 2|1 over 1|2 (R1685)
            best[k + 1] = (total, i, state)


def pages(cut: Cut) -> Plan | None:
    """Best page partition: (first, last, rows) per page, by F(k) = min F(i-1) + page(i, k) + w_p.

    None when no page fits a state at all.
    """
    n = len(cut.seq)
    best: Best = [((n + 1, 0), -1, None)] * (n + 1)
    best[0] = ((0, 0), -1, None)
    sizes = row_sizes(cut)
    kept = kept_spans(cut, sizes)
    for i in range(n):
        if best[i][0][0] <= n:
            _relax(best, i, rows(cut, i, sizes), cut, kept)
    return _unwind(best, n)


def _unwind(best: Best, n: int) -> Plan | None:
    out: Plan = []
    k = n
    while k > 0:
        _, i, state = best[k]
        if state is None:
            return None
        out.append((i, k - 1, state))
        k = i
    return out[::-1]


def _thin_page(cut: Cut, unit: str, i: int, share: float, page: int) -> Finding:
    block = cut.seq[i].block
    floor = cut.options.min_fill
    text = f"unit {unit}, block {block}: page filled {share:.0%} (below min_fill {floor:.0%}): no cut of the blocks fills it more"
    return Finding("FILL_UNDER_MIN", text, page, block)


def page_findings(cut: Cut, plan: Plan, first: int, unit: str) -> tuple[Finding, ...]:
    """FILL_UNDER_MIN for a thin page kept, OUTLINE_SPLIT for a together set no row holds; PAGE_OVERFLOW is widen.overflows'."""
    out: list[Finding] = []
    row = rows_of(plan)
    for p, (i, k, state) in enumerate(plan):
        last = k == len(cut.seq) - 1 or cut.seq[k + 1].forced_break_before
        if not last and fill(state, cut) < cut.options.min_fill:
            out.append(_thin_page(cut, unit, i, fill(state, cut), first + p))
        out += _split_sets(cut, range(i, k + 1), row, first + p)
    return (*out, *_split_sheets(cut, plan, first))


def _split_sets(cut: Cut, span: range, row: Mapping[int, int], number: int) -> list[Finding]:
    """OUTLINE_SPLIT once for each together set that no row holds and whose items stand in more than one row of the page."""
    rows: dict[str, set[int]] = {}
    for q in span:
        if cut.loose[q] and (group := cut.seq[q].together_key) is not None:
            rows.setdefault(group, set()).add(row[q])
    return [
        Finding("OUTLINE_SPLIT", f"unit {g}: its members stand in {len(r)} rows, one frame each: no row holds them", number, g)
        for g, r in rows.items()
        if len(r) > 1
    ]


def _split_sheets(cut: Cut, plan: Plan, first: int) -> list[Finding]:
    """SHEET_OVERFLOWS once for each sheet whose items stand on more than one page, naming the pages."""
    pages_of: dict[tuple[str, ...], list[int]] = {}
    for p, (i, k, _) in enumerate(plan):
        for sheet in dict.fromkeys(cut.seq[q].sheet for q in range(i, k + 1)):
            if sheet is not None:
                pages_of.setdefault(sheet, []).append(first + p)
    return [Finding("SHEET_OVERFLOWS", _overflow_text(sheet, n), min(n), sheet[0]) for sheet, n in pages_of.items() if len(n) > 1]


def _overflow_text(sheet: Sequence[str], pages: Sequence[int]) -> str:
    names = " and ".join(f"={g}" for g in sheet)
    verb, fix = ("do", "name fewer groups in the call") if len(sheet) > 1 else ("does", "make the group smaller")
    at = ", ".join(map(str, pages))
    return f"{names} {verb} not fit one page (pages {at}): {fix}, or draw on a larger paper with fr.settings(paper=...)"
