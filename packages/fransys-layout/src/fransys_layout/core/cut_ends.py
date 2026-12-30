"""Stage 4: the row and the pin of each reference end the cut plans (layout-0292).

`ref_pins` lists the pins of each lane's net, each with its position in the unit's sequence.
Both ends of a reference name the pins of the conductors that run over the cut (R7425, `over_cut`): an arrow stands for all of its
trunk's, a tag pair for one.
"""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import replace
from typing import TYPE_CHECKING

from .cut_bundle import bundled
from .cut_costs import is_pair, ref_name
from .ref_kind import kind_of
from .values import Ref, RefEnd, RefKind

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping, Sequence

    from .cut_dp import Plan, RowState
    from .flow_values import FlowGraph
    from .values import PinRef

Placed = tuple[tuple[int, "PinRef"], ...]
Lanes = tuple[Placed, ...]
#: Each position's page and row in the plan.
Maps = tuple["Mapping[int, int]", "Mapping[int, int]"]


def ref_pins(flow: FlowGraph, pos: Mapping[str, int], net_of: Mapping[PinRef, str]) -> dict[str, Lanes]:
    """The pins of each fan lane's and cross link's net that stand in the sequence, column cells included, each with its position.

    A trunk's lane has no pin that only a cross link ends at: the trunk draws no line for it (R7523).
    """
    at = {a.pin.sym: pos[a.node] for e in (*(f.attached for f in flow.fans), *(x.ends for x in flow.cross_links)) for a in e if a.node in pos}
    at |= {x.sym: pos[c.id] for c in flow.columns if c.id in pos for ln in c.lanes for x in ln.cells} | dict(pos)
    held: dict[str, list[tuple[int, PinRef]]] = {}
    for pin, net in net_of.items():
        if pin.sym in at:
            held.setdefault(net, []).append((at[pin.sym], pin))
    off = {a.pin for x in flow.cross_links for a in x.ends} - {a.pin for f in flow.fans for a in f.attached}
    out = {ref_name(f): tuple(tuple(x for x in held.get(net, ()) if is_pair(f) or x[1] not in off) for net in f.nets) for f in flow.fans}
    for link in flow.cross_links:
        out.setdefault(link.net, (tuple(held.get(link.net, ())),))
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


def _has_pin(ln: Placed, at: int, page_of: Mapping[int, int]) -> bool:
    """Whether lane `ln` has a pin on `at`'s page."""
    return any(page_of[i] == page_of[at] for i, _ in ln)


def over_cut(lanes: Lanes, cut: int, maps: Maps, conductors: Collection[tuple[PinRef, PinRef]]) -> Lanes:
    """The conductors a cut severs: every one of `lanes` that runs over it, to a pin of any page (R7425).

    One whose pins stand on the two rows at the cut comes first, then the one nearest the cut, ties in `conductors` order.
    """
    page_of, row_of = maps
    row = {i: (page_of[i], row_of[i]) for i in page_of}
    out: list[Placed] = []
    for ln in lanes:
        at = {p: i for i, p in ln}
        over = [((at[a], a), (at[b], b)) for x, y in conductors if x in at and y in at for a, b in ((x, y), (y, x)) if at[a] <= cut < at[b]]
        out += sorted(dict.fromkeys(over), key=lambda p: ((row[p[0][0]] != row[cut]) + (row[p[1][0]] != row[cut + 1]), p[1][0] - p[0][0]))
    return tuple(out)


def lane_ends(near: Lanes, lanes: Lanes, ats: Sequence[tuple[int, str]], maps: Maps) -> tuple[RefEnd, ...]:
    """The two ends of a reference: each names its side's pin of the first conductor of `near`, the others' in `also` (BUNDLE-ARROW).

    A cut no conductor runs over has no ends: the reference is not planned (R547). A page with no pin of `lanes` names none.
    """
    page_of, row_of = maps
    if not near:
        return ()
    return tuple(
        bundled(RefEnd(page_of[q], c, near[0][side][1], row_of[q]), dict.fromkeys(pair[side][1] for pair in near[1:]))
        if any(_has_pin(ln, q, page_of) for ln in lanes)
        else RefEnd(page_of[q], c, None, row_of[q])
        for side, (q, c) in enumerate(ats)
    )


def _linked(prev: Ref, ref: Ref) -> Ref:
    """The two as one, from where the first begins: no pin stands between them, so the pins of `ref` are those of both (R7425)."""
    begin, (own, end) = prev.ends[0], ref.ends
    return replace(ref, ends=(replace(begin, pin=own.pin or begin.pin, also=own.also if own.pin else begin.also), end))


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
            kept = _linked(prev, ref)
            out[last[key]] = None
        last[key] = len(out)
        out.append(kept)
    return [r for r in out if r is not None]


def link_over_empty_rows(refs: Sequence[Ref], rows: Mapping[str, frozenset[tuple[int, int]]]) -> list[Ref]:
    """An arrow end stands only in a (page, row) where its fan has a trunk (layout-0337).

    Two arrows of one fan meeting in a row with none become one; an arrow left with an end in
    such a row is dropped, the next page carrying the net.
    """
    out: list[Ref | None] = []
    last: dict[str, int] = {}
    for ref in refs:
        kept = ref
        if kind_of(ref) is RefKind.ARROW:
            prev = out[last[ref.net]] if ref.net in last else None
            if prev is not None and _meets_empty(prev, ref, rows[ref.net]):
                kept = _linked(prev, ref)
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
