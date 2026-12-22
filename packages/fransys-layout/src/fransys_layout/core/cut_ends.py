"""Stage 4: the row and the pin of each reference end the cut plans (layout-0292).

`ref_pins` lists the pins a fan or net names by lane, each with its position in the unit's
sequence. Both ends of a reference name pins of one lane (R544): the first lane, in the fan's
`nets` order, with a pin on each page the fan has pins on. An end names the pin of that lane on
its page nearest the end's own position, ties by its symbol's rank, then by pin name; a page with none names no pin.
"""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import replace
from typing import TYPE_CHECKING

from fransys_model.kernel import natural_key

from .cut_bundle import bundled
from .cut_costs import ref_name
from .errors import CoreError
from .ref_kind import kind_of
from .values import Ref, RefEnd, RefKind

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from .cut_dp import Plan, RowState
    from .flow_values import Attach, Fan, FlowGraph
    from .values import PinRef

Placed = tuple[tuple[int, "PinRef"], ...]
Lanes = tuple[Placed, ...]
#: Each position's page and row in the plan, and each symbol's rank (`order.sym_ranks`).
Maps = tuple["Mapping[int, int]", "Mapping[int, int]", "Mapping[str, int]"]


class ReferenceLaneError(CoreError):
    """Crossing lanes share no one lane that serves every page they have pins on."""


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


def end_at(at: int, column: str, placed: Placed, maps: Maps) -> RefEnd:
    """The end of a reference at position `at`, whose column is `column`."""
    page_of, row_of, ranks = maps
    page = page_of[at]
    near = [(abs(i - at), ranks[p.sym], natural_key(p.pin), p) for i, p in placed if page_of[i] == page]
    pin = min(near, key=lambda n: n[:3])[3] if near else None
    return RefEnd(page, column, pin, row_of[at])


def _near(ln: Placed, at: int, column: str, cut: int, maps: Maps) -> RefEnd:
    """The end at `at` on lane `ln`: its pin on `at`'s page and side of the cut, else a pass-through lane's nearest pin on the page (BUNDLE-ARROW)."""
    on_side = tuple(x for x in ln if _same_side(x[0], at, cut) and maps[0][x[0]] == maps[0][at])
    return end_at(at, column, on_side or ln, maps)


def _same_side(i: int, at: int, cut: int) -> bool:
    """Whether positions `i` and `at` lie on one side of the cut after position `cut`."""
    return (i <= cut) == (at <= cut)


def _has_pin(ln: Placed, at: int, cut: int, page_of: Mapping[int, int]) -> bool:
    """Whether lane `ln` has a pin on `at`'s page and `at`'s side of the cut."""
    return any(page_of[i] == page_of[at] and _same_side(i, at, cut) for i, _ in ln)


def _runs(ln: Placed, at: int, cut: int, page_of: Mapping[int, int]) -> bool:
    """False when lane `ln` has pins on `at`'s page and none on `at`'s side of the cut: a row cut keeps its page's lanes (BUNDLE-ARROW)."""
    return _has_pin(ln, at, cut, page_of) or not any(page_of[i] == page_of[at] for i, _ in ln)


def lane_ends(
    name: str,
    lanes: Lanes,
    ats: Sequence[tuple[int, str]],
    maps: Maps,
) -> tuple[RefEnd, ...]:
    """The two ends of a reference of `name`, both on one crossing lane.

    A cut that no lane crosses has no ends: the arrow is not planned (R547). A page where no
    crossing lane has a pin names none. Crossing lanes that split the ends raise (R545).
    """
    cut, page_of = ats[0][0], maps[0]
    crossing = [ln for ln in lanes if ln and min(i for i, _ in ln) <= cut < max(i for i, _ in ln)]
    if not crossing:
        return ()
    needed = [q for q, _ in ats if any(_has_pin(ln, q, cut, page_of) for ln in crossing)]  # a page no crossing lane has a pin on names none
    lane = next((ln for ln in crossing if all(_has_pin(ln, q, cut, page_of) for q in needed)), None)
    if lane is None:
        msg = (
            f"cut: reference {name}: lanes cross the cut but none has a pin on each end's page and side "
            f"(positions {min(needed)} and {max(needed)}); an arrow joins one lane, so give the fan a lane "
            "with a pin on each"
        )
        raise ReferenceLaneError(msg)
    runs = [ln for ln in crossing if ln is not lane and all(_runs(ln, q, cut, page_of) for q in needed)]
    return tuple(bundled(_near(lane, q, c, cut, maps), [p for ln in runs if q in needed and (p := _near(ln, q, c, cut, maps).pin)]) for q, c in ats)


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
