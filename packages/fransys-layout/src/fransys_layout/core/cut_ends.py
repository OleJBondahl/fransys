"""Stage 4: the row and the pin of each reference end the cut plans (layout-0292).

`ref_pins` lists the pins a fan or net names by lane, each with its position in the unit's
sequence. Both ends of a reference name pins of one lane (R544): the first lane, in the fan's
`nets` order, that crosses the cut. An end names the pin of that lane nearest the end's own
position, on its page if it has one there, ties by symbol rank, then pin name; a tag's lane is one conductor.
"""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import replace
from typing import TYPE_CHECKING

from fransys_model.kernel import natural_key

from .cut_bundle import bundled
from .cut_costs import ref_name
from .ref_kind import kind_of
from .values import Ref, RefEnd, RefKind

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping, Sequence

    from .cut_dp import Plan, RowState
    from .flow_values import Attach, Fan, FlowGraph
    from .values import PinRef

Placed = tuple[tuple[int, "PinRef"], ...]
Lanes = tuple[Placed, ...]
#: Each position's page and row in the plan, and each symbol's rank (`order.sym_ranks`).
Maps = tuple["Mapping[int, int]", "Mapping[int, int]", "Mapping[str, int]"]


def _placed(ends: Sequence[Attach], pos: Mapping[str, int]) -> Placed:
    """The pins of `ends` that stand in this unit's sequence, as the cut's span counts them."""
    return tuple((pos[n], a.pin) for a in ends if (n := a.node) in pos)


def _lanes(fan: Fan, pos: Mapping[str, int]) -> Lanes:
    """The placed pins of each net of the fan, in the order of `fan.nets`."""
    ends = fan.attached
    return tuple(_placed([a for a in ends if a.net == net], pos) for net in fan.nets)


def ref_pins(flow: FlowGraph, pos: Mapping[str, int]) -> dict[str, Lanes]:
    """Every pin a fan (by lane) or a cross link names, with its position in the sequence."""
    out = {ref_name(f): _lanes(f, pos) for f in flow.fans}
    for link in flow.cross_links:
        first, *rest = out.get(link.net, ((),))
        out[link.net] = (tuple(dict.fromkeys((*first, *_placed(link.ends, pos)))), *rest)
    return out


def row_starts(state: RowState) -> list[int]:
    """The positions where a row of this page begins after its first, ascending."""
    out: list[int] = []
    st = state
    while st.prev is not None:
        out.append(st.start)
        st = st.prev
    return sorted(out)


def rows_of(plan: Plan) -> dict[int, int]:
    """The row, within its page, of each position the plan covers."""
    return {q: bisect_right(row_starts(state), q) for first, last, state in plan for q in range(first, last + 1)}


def end_at(at: int, column: str, placed: Placed, maps: Maps, *, passing: bool = False) -> RefEnd:
    """The end of a reference at position `at`, whose column is `column`; `passing`: a pin of any page may be named."""
    page_of, row_of, ranks = maps
    page = page_of[at]
    near = [(abs(i - at), ranks[p.sym], natural_key(p.pin), p) for i, p in placed if passing or page_of[i] == page]
    pin = min(near, key=lambda n: n[:3])[3] if near else None
    return RefEnd(page, column, pin, row_of[at])


def _near(ln: Placed, at: int, column: str, cut: int, maps: Maps) -> RefEnd:
    """The end at `at` on lane `ln`: its pin on `at`'s page and side of the cut, else on the page, else its nearest pin (BUNDLE-ARROW)."""
    here = tuple(x for x in ln if maps[0][x[0]] == maps[0][at])
    side = tuple(x for x in here if _same_side(x[0], at, cut))
    return end_at(at, column, side or here or ln, maps, passing=not here)  # no pin here: the lane passes through the page


def _same_side(i: int, at: int, cut: int) -> bool:
    """Whether positions `i` and `at` lie on one side of the cut after position `cut`."""
    return (i <= cut) == (at <= cut)


def _has_pin(ln: Placed, at: int, page_of: Mapping[int, int]) -> bool:
    """Whether lane `ln` has a pin on `at`'s page."""
    return any(page_of[i] == page_of[at] for i, _ in ln)


def conductor_lanes(lanes: Lanes, cut: int, maps: Maps, conductors: Collection[tuple[PinRef, PinRef]]) -> Lanes:
    """The lane of a tag pair: the conductor nearest the cut that joins the net's two pages round it; none when no one conductor does (R6557)."""
    page_of, pins = maps[0], [x for ln in lanes for x in ln]
    # the nearest page on each side that holds a pin of the net: a page with none is passed, so each cut over it picks alike
    before = max((page_of[i] for i, _ in pins if i <= cut), default=0)
    after = min((page_of[i] for i, _ in pins if i > cut), default=0)
    left, right = [x for x in pins if x[0] <= cut and page_of[x[0]] == before], [x for x in pins if x[0] > cut and page_of[x[0]] == after]
    # the first nearest pair in `conductors` order (`Facts.far_ends`, already ranked); it may list a conductor one way only
    pairs = [(a, b) for x, y in conductors for a in left for b in right if (a[1], b[1]) in ((x, y), (y, x))]
    gap = min((b[0] - a[0] for a, b in pairs), default=0)
    return tuple(pair for pair in pairs if pair[1][0] - pair[0][0] == gap)[:1]


def wired_over(lanes: Lanes, cut: int, conductors: Collection[tuple[PinRef, PinRef]]) -> Lanes:
    """An arrow's lanes, less each pin with no conductor over the cut that shares its position with one that has: the arrow ends at that one."""
    side = {p: i <= cut for ln in lanes for i, p in ln}
    over = {p for pair in conductors if {side.get(q) for q in pair} == {True, False} for p in pair}
    return tuple(tuple(x for x in ln if x[1] in over or all(i != x[0] or p not in over for i, p in ln)) for ln in lanes)


def lane_ends(lanes: Lanes, ats: Sequence[tuple[int, str]], maps: Maps) -> tuple[RefEnd, ...]:
    """The two ends of a reference, both on the first crossing lane; each other crossing lane is in `also` (BUNDLE-ARROW).

    A cut that no lane crosses has no ends: the arrow is not planned (R547). A page where the fan has no pin names none.
    """
    cut, page_of = ats[0][0], maps[0]
    crossing = [ln for ln in lanes if ln and min(i for i, _ in ln) <= cut < max(i for i, _ in ln)]
    if not crossing:
        return ()
    lane, *others = crossing
    return tuple(
        bundled(_near(lane, q, c, cut, maps), [p for ln in others if (p := _near(ln, q, c, cut, maps).pin)])
        if any(_has_pin(ln, q, page_of) for ln in lanes)
        else RefEnd(page_of[q], c, None, maps[1][q])
        for q, c in ats
    )


def link_over_pinless(refs: Sequence[Ref]) -> list[Ref]:
    """A page where a reference has no pin gets no end: the pages on either side are linked.

    Two refs of one name meet on a page whose end names no pin; they become one, from the first's
    left end to the second's right end.
    """
    out: list[Ref | None] = []
    last: dict[tuple[str, str], int] = {}
    for ref in refs:
        key = (ref.net, kind_of(ref))
        kept = ref
        if key in last and (prev := out[last[key]]) is not None and prev.ends[1].pin is None and prev.ends[1].page == ref.ends[0].page:
            kept = replace(ref, ends=(prev.ends[0], ref.ends[1]))
            out[last[key]] = None
        last[key] = len(out)
        out.append(kept)
    return [r for r in out if r is not None]


def link_over_empty_rows(refs: Sequence[Ref], rows: Mapping[str, frozenset[tuple[int, int]]]) -> list[Ref]:
    """An arrow end stands only in a (page, row) where its fan has a trunk (layout-0337).

    Two arrows of one fan meeting in a row with none become one; an arrow left with an end in
    such a row is dropped, the copy or the next page carrying the net.
    """
    out: list[Ref | None] = []
    last: dict[str, int] = {}
    for ref in refs:
        kept = ref
        if kind_of(ref) is RefKind.ARROW:
            prev = out[last[ref.net]] if ref.net in last else None
            if prev is not None and _meets_empty(prev, ref, rows[ref.net]):
                kept = replace(ref, ends=(prev.ends[0], ref.ends[1]))
                out[last[ref.net]] = None
            last[ref.net] = len(out)
        out.append(kept)
    return [r for r in out if r is not None and _stands(r, rows)]


def _empty(end: RefEnd, rows: frozenset[tuple[int, int]]) -> bool:
    return (end.page, end.row) not in rows


def _meets_empty(prev: Ref, ref: Ref, rows: frozenset[tuple[int, int]]) -> bool:
    return (prev.ends[1].page, prev.ends[1].row) == (ref.ends[0].page, ref.ends[0].row) and _empty(ref.ends[0], rows)


def _stands(ref: Ref, rows: Mapping[str, frozenset[tuple[int, int]]]) -> bool:
    if kind_of(ref) is not RefKind.ARROW:
        return True
    return not any(_empty(e, rows[ref.net]) for e in ref.ends)
