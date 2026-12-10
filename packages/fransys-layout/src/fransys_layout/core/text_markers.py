"""Stage 8a: one Marker for each end of each planned reference, placed from the placement alone.

Ends of a reference go in the order (page, row of the column, pin); every tie breaks by
`natural_key`. Markers on one side of one row whose boxes overlap along the edge take
`intervals.stem_levels`, one box further out per level. It reads no `Routes`; the text printed
beside it is the builder's.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, NamedTuple

from fransys_model.kernel import natural_key

from .anchors import MARKED, Stood, anchor_pages, page_keeps
from .clearance import Keep, clear, own_end, through_keeps
from .errors import CoreError
from .geometry import inset, inside, marker_box, overlaps, tag_lines_of
from .hang_levels import staggered
from .net_keys import net_of_key
from .outputs import Demand, Marker
from .ref_kind import LONE_KINDS, kind_of
from .row_extent import grid_up
from .stand_fit import Limits, fit
from .text_ends import bundle_nets, end_stand, legless_pins, mark_env, pin_keeps, who
from .values import Box, Finding, RefKind, StandClass

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from .flow_values import CutResult
    from .outputs import Placement
    from .route_fixed import Fixed
    from .text_ends import MarkEnv, Stand
    from .values import Options, PinRef, PlacementProblem, Ref, RefEnd, Size

_MOVED_BY_ROOM = frozenset({"footprint", "body", "keepout"})  # the keeps a room grant moves away; every other keep stays where the slot meets it


def _order(env: MarkEnv, ref: Ref, end: RefEnd) -> tuple[object, ...]:
    """The sort key of an end; an end with no pin, or an arrow end with no row, is refused."""
    if end.pin is None or (end.row is None and kind_of(ref) is RefKind.ARROW):
        what = "pin" if end.pin is None else "row"
        msg = f"marks: {who(ref)}: the end names no {what}; stage 4 fills RefEnd.row and pin"
        raise CoreError(msg)
    row = () if end.row is None else (end.row,)  # a stub, copy or spilled tag stands in no row
    column = env.columns[end.column] if end.column else ()
    return end.page, row, column, env.ranks[end.pin.sym], natural_key(end.pin.pin)


def stand_ref(env: MarkEnv, ref: Ref) -> list[tuple[Marker, Stand]]:
    """One marker and its stand for each end of `ref`, in the order of its ends."""
    ends = sorted(ref.ends, key=lambda e: _order(env, ref, e))
    stands = [end_stand(env, ref, e, i) for i, e in enumerate(ends)]
    out = []
    for end, st in zip(ends, stands, strict=True):
        lines = tag_lines_of(env.options, len(ref.ends)) if kind_of(ref) is RefKind.TAG else 0
        mk = Marker(ref.net, kind_of(ref), end.page, st.x, st.y, st.end, st.orient, ref.cut, end.also, end.far, end.stand, st.span, lines=lines)
        out.append((mk, st))
    return out


def _along_x(st: Stand) -> bool:
    """A marker above or below its end lines up along x; one beside it, along y."""
    return st.side in "NS"


def _moved(m: Marker, st: Stand, level: int, step: int) -> Marker:
    """The marker `level` steps further out on its side."""
    sign = 1 if st.side in "ES" else -1
    if _along_x(st):
        return replace(m, y=m.y + sign * level * step)
    return replace(m, x=m.x + sign * level * step)


def _toward(b: Box, at: tuple[int, int], side: str) -> bool:
    """True when a segment box `b` that ends at `at` runs out on `side`: into the marker's box, not away from it."""
    return {"N": b.y < at[1], "S": b.y + b.h > at[1], "W": b.x < at[0], "E": b.x + b.w > at[0]}[side]


def _fed(m: Marker, st: Stand, keeps: Mapping[int, Sequence[Keep]]) -> bool:
    """True for a marker a fixed wire arrives at from behind it: it never moves (R879).

    A boundary stub has no such wire: a wire that ends at its stand and runs on under its box is the pin's own (R920).
    """
    at = (m.x, m.y)
    return any(k.kind == "wire" and any(own_end(at, e) for e in k.ends) and not _toward(k.box, at, st.side) for k in keeps.get(m.page, ()))


def _leads(m: Marker) -> bool:
    """True for a stub that stands at a leg or trunk end: fed, it may step out on a lead wire (NEXT-SLOT); a pin stand has its lead from the pin."""
    return m.kind is RefKind.STUB and m.stand is not StandClass.PIN


def _lanes(m: Marker, st: Stand, keeps: Sequence[Keep], ctx: tuple[Options, frozenset[str]]) -> tuple[tuple[str, tuple[int, int]], ...]:
    """The net and end of each other bundle wire that arrives at the stand line under the box of `m`: the lanes its span reaches (R4736).

    A lane above its own, or one that stops short, lies outside `lane_span` and is the lead of another marker; none is dropped.
    """
    options, bundle = ctx
    box, axis = marker_box(m, options), 0 if st.side in "EW" else 1
    lo, hi = (box.y, box.y + box.h) if axis == 0 else (box.x, box.x + box.w)
    other = 1 - axis
    stands = [k for k in keeps if k.kind == "marker"]
    ends = [(k.owner, e) for k in keeps if k.kind == "wire" and k.owner in bundle and k.owner != m.net for e in k.ends]
    ends = [
        (net, e)
        for net, e in ends
        if not any(s.net == net and s.box.x <= e[0] <= s.box.x + s.box.w and s.box.y <= e[1] <= s.box.y + s.box.h for s in stands)
    ]
    return tuple(dict.fromkeys(c for c in ends if c[1][axis] == (m.x, m.y)[axis] and lo <= c[1][other] <= hi and c[1][other] != (m.x, m.y)[other]))


def _led(m: Marker, first: Marker, st: Stand, ctx: tuple[Sequence[Keep], Options, frozenset[str]]) -> Marker:
    """`m` stepped out from its stand `first`: it carries the stand and each further lane that ends there, for a lead each (NEXT-SLOT, R4736)."""
    here, options, bundle = ctx
    return replace(m, leads=((m.net, (first.x, first.y)), *_lanes(first, st, here, (options, bundle))))


def _room(m: Marker, st: Stand, options: Options) -> Demand:
    """The room on the marker's side of its owner that holds its drawn box: its reach from the stand and the label gap (layout-0559).

    The room is a vertical reach: a marker beside its end (E, W) asks above, as every room did before R1961.
    """
    box = marker_box(m, options, drawn=True)
    ask = Demand("", 0, max(st.y - box.y, box.y + box.h - st.y, 0) + options.label_gap, m.end.sym)
    return replace(ask, side=st.side) if st.side in "NS" else ask  # E and W take Demand.side's default


def _along(lead: Box, k: Keep) -> bool:
    """True for a wire keep that runs along the lead on its line: a crossing wire is passed (NEXT-SLOT), one on the line is the lead's own way."""
    if k.kind != "wire":
        return False
    a0, a1 = (lead.x, lead.x + lead.w) if lead.h == 0 else (lead.y, lead.y + lead.h)
    b0, b1 = (k.box.x, k.box.x + k.box.w) if lead.h == 0 else (k.box.y, k.box.y + k.box.h)
    flat = (k.box.h == 0 and k.box.y == lead.y) if lead.h == 0 else (k.box.w == 0 and k.box.x == lead.x)
    return flat and min(a1, b1) > max(a0, b0)


def _ends_on(m: Marker, k: Keep) -> bool:
    """True for a wire keep that the lead's far end lies on: a T with no dot (R4793)."""
    return k.kind == "wire" and k.box.x <= m.x <= k.box.x + k.box.w and k.box.y <= m.y <= k.box.y + k.box.h


def _lead_hit(m: Marker, st: Stand, keeps: Sequence[Keep], mine: frozenset[str]) -> tuple[Keep, ...]:
    """The bodies but its own pin symbol's and the foreign wires the lead passes, runs along or ends on (R2282, R4767, R4793)."""
    lead = Box(min(m.x, st.x), min(m.y, st.y), abs(m.x - st.x), abs(m.y - st.y))
    bodies = through_keeps(lead, [k for k in keeps if k.kind == "body" and k.owner != m.end.sym], ((st.x, st.y), (m.x, m.y)), frozenset(), {})
    return (*bodies, *(k for k in keeps if k.owner not in mine and (_along(lead, k) or (lead.w + lead.h > 0 and _ends_on(m, k)))))


class Standing(NamedTuple):
    """Where a marker stands (None: nowhere), the room it asks for (None: none) and whether it stands blocked (MARKER_STOOD_BLOCKED)."""

    marker: Marker | None
    ask: Demand | None
    blocked: bool = False


def _owners(m: Marker, own: Mapping[str, frozenset[str]]) -> tuple[frozenset[str], frozenset[str]]:
    """The nets and symbols a marker's box may meet, and those of a sibling fan: exempt beside the box, never under it (R1063, R1104)."""
    owner = own.get(m.net, frozenset()) | own.get(m.end.sym, frozenset()) | {m.end.sym}  # a marker of any kind stands on its own unit's frame line
    return owner, frozenset({m.net, net_of_key(m.net), m.end.sym})


def _open(m: Marker, options: Options, hit: Sequence[Keep], seen: Sequence[Keep], mine: frozenset[str]) -> bool:
    """True when the slot holds the marker: it hits no keep, and its box lies on no foreign wire (R4767)."""
    wires = [k for k in seen if k.kind == "wire"]
    drawn = marker_box(m, options, drawn=True)
    return (
        not hit
        and not any(k.kind == "text" and overlaps(drawn, k.box) for k in seen)
        and not clear(inset(marker_box(m, options)), wires, {}, own=mine)
    )


def _stride(m: Marker, st: Stand, options: Options, seen: Sequence[Keep], step: int) -> int:
    """The way on to the next slot: just past the nearest text, marker or wire edge its drawn box meets, on the grid, at most a step (R4237)."""
    box = marker_box(m, options, drawn=True)
    hit = [k.box for k in seen if k.kind in ("text", "marker", "wire") and overlaps(box, k.box)]
    if not hit:
        return step
    far = {
        "N": min(box.y + box.h - t.y for t in hit),
        "S": min(t.y + t.h - box.y for t in hit),
        "W": min(box.x + box.w - t.x for t in hit),
        "E": min(t.x + t.w - box.x for t in hit),
    }[st.side]
    return min(step, grid_up(far + 1, options.wiring_grid))


def _cure(cure: Marker | None, m: Marker, options: Options, seen: Sequence[Keep], owner: frozenset[str]) -> Marker | None:
    """The first slot `m` that only lacks room: no keep a room grant cannot move (wire, pin, text, frame, anchor) is hit (R2411)."""
    if cure is not None:
        return cure
    return m if all(k.kind in _MOVED_BY_ROOM for k in fit(marker_box(m, options), seen, owner, None, (m.x, m.y)) or ()) else None


def _floor(m: Marker, st: Stand, options: Options, area: Size, ask: Marker | None = None) -> Standing:
    """The marker stands blocked where it is while its drawn box is inside the page (R2411); `ask` sizes the room Demand (none: no Demand)."""
    if inside(marker_box(m, options, drawn=True), area):
        return Standing(m, None if ask is None else _room(ask, st, options), blocked=True)
    return Standing(None, _room(ask or m, st, options))


def _hit(m: Marker, st: Stand, page: tuple[Options, Size], seen: tuple[Sequence[Keep], frozenset[str]]) -> tuple[Keep, ...] | None:
    """The keeps the marker's box at its slot hits; None: it leaves the page or its row band."""
    options, area = page
    limits = Limits(area, st.band)._replace(drawn=marker_box(m, options, drawn=True))
    return fit(marker_box(m, options), seen[0], seen[1], limits, (m.x, m.y))


def _slot(m: Marker, st: Stand, step: int, ctx: tuple[Options, Size, Mapping[int, Sequence[Keep]], Mapping[str, frozenset[str]]]) -> Standing:
    """The first slot from `m` outward on the page and clear of other nets' pins and lead ends (R845); a stub steps out along its side (R920).

    None clear: `m` stands while its drawn box is inside the page (R2411);
    the room it asks is sized from a cure that fits without room; a cure that needs room asks none (R4247).
    """
    options, area, keeps, own = ctx
    here = keeps.get(m.page, ())
    seen = [k for k in here if k.kind not in ("footprint", "body")]  # the stand itself is as the placement left it
    owner, mine = _owners(m, own)
    fed, first, cure = _fed(m, st, keeps), m, None  # the wire that feeds a marker belongs to its stand
    if st.mating:  # a stub at its pin's mating port does not slide; a collision there stands it blocked
        return _floor(m, st, options, area)._replace(blocked=_hit(m, st, (options, area), (seen, owner)) != ())
    if not st.stood:  # the lane end found no stand at placement: no room (layout-0507)
        return Standing(None, _room(m, st, options))
    while (hit := _hit(m, st, (options, area), (seen, owner))) is not None:
        if _open(m, options, hit or _lead_hit(m, st, here, mine), seen, mine):
            return Standing(
                _led(m, first, st, (here, options, owner)) if fed and m != first else m, None
            )  # a fed stub steps out on a lead (NEXT-SLOT)
        if fed and not _leads(m):  # a fed arrow, copy or pin-stand marker stands (R2210)
            return _floor(m, st, options, area)
        cure = _cure(cure, m, options, seen, owner)
        m, seen = _moved(m, st, 1, _stride(m, st, options, seen, step)), here
    cure = _cure(cure, m, options, seen, owner)
    clear = cure is not None and fit(marker_box(cure, options), seen, owner, None, (cure.x, cure.y)) == ()  # R4247: the clear slot stays
    return _floor(first, st, options, area, cure or first if clear or cure is None else None)  # a cure that needs room asks none (layout-0656)


def stagger(
    pairs: Sequence[tuple[Marker, Stand]],
    options: Options,
    area: Size,
    keeps: Mapping[int, Sequence[Keep]],
    own: Mapping[str, frozenset[str]],
) -> list[Standing]:
    """Markers on one side of one row that overlap along the edge stand one drawn box further out each (R453).

    A slot off the page (R436) or on another net's pin or lead end (R845) is refused; none left stands at the first when its drawn box is
    inside the page, and its room Demand goes on (layout-0559, R2411). A stub at its pin's mating port takes no level, off it it stands on no node.
    """
    got = staggered(
        [marker_box(m, options, drawn=True) for m, _ in pairs],
        [(m.page, st.side) for m, st in pairs],
        [m.x if _along_x(st) else m.y for m, st in pairs],
        [_along_x(st) for _, st in pairs],
    )
    stood = {pg: list(ks) for pg, ks in keeps.items()}
    out: list[Standing] = []
    for (m, st), (lv, step) in zip(pairs, got, strict=True):
        put = _slot(_moved(m, st, 0 if st.mating or _fed(m, st, keeps) else lv, step), st, step, (options, area, stood, own))
        put = put._replace(blocked=True) if put.marker is not None and st.blocked else put  # the lane end stands blocked: its marker does too
        out.append(put)
        if placed := put.marker:  # a placed box is a keep for every marker after it, owned by its marker, not its net (KI-1006, R4030, R4676)
            owner = f"{placed.net}@{placed.end.sym}.{placed.end.pin}/{placed.x},{placed.y}"
            stood.setdefault(placed.page, []).append(Keep("", marker_box(placed, options, drawn=True), "marker", owner, placed.net))
    return out


def _all_keeps(env: MarkEnv, placement: Placement, problem: PlacementProblem, options: Options, fixed: Mapping[int, Fixed]) -> dict[int, list[Keep]]:
    """Every page's keeps a marker clears: pins, fixed wires, the labels that stand, unit frames and anchor outlines."""
    pins = pin_keeps(env)
    anchored, _ = anchor_pages(placement, problem, options)
    out = {}
    for pg in placement.pages:
        pair = fixed.get(pg.page)
        wires, labels = (pair.trunks.wires, pair.labels) if pair else ((), ())
        stood = page_keeps(pg, Stood((), anchored, placement.outlines, wires, labels), problem, options, MARKED)
        texts = [Keep("", t, "text", p.sym) for p in pg.placed for t in p.texts]
        out[pg.page] = [*pins.get(pg.page, []), *stood, *texts]
    return out


def placed_marks(
    cut: CutResult, placement: Placement, problem: PlacementProblem, options: Options, fixed: Mapping[int, Fixed]
) -> tuple[tuple[Marker, ...], tuple[Finding, ...], tuple[Demand, ...], tuple[PinRef, ...]]:
    """The markers inside the page, MARKER_UNPLACED for each other and the room Demand of each (layout-0559).

    A kept marker that stands blocked gets one MARKER_STOOD_BLOCKED. A slot on a fixed wire is refused as on another net's pin (R872).
    A pair (not a stub or copy) keeps all its ends or none and raises one MARKER_UNPLACED: an arrow, a tag or a star (R1488, R1566).
    """
    env = mark_env(cut, placement, problem, options)
    keeps = _all_keeps(env, placement, problem, options, fixed)
    env = replace(env, keeps=keeps)
    per_ref = [stand_ref(env, ref) for ref in cut.spec.reference_plan]
    own = {r.net: bundle_nets(env, r.net) for r in cut.spec.reference_plan}
    for key, members in problem.hints.frames:
        own.update({sym: own.get(sym, frozenset()) | {key} for sym in members})
    out = iter(placed := stagger([p for ps in per_ref for p in ps], options, problem.area, keeps, own))
    kept: list[Marker] = []
    missed: list[Finding] = []
    for ref, ps in zip(cut.spec.reference_plan, per_ref, strict=True):
        got = [next(out) for _ in ps]
        missed += _missed(ref, ps, got)
        if kind_of(ref) in LONE_KINDS or all(k.marker for k in got):
            kept += [k.marker for k in got if k.marker]
            missed += [_stood(k.marker) for k in got if k.marker and k.blocked]
    return tuple(kept), tuple(missed), tuple(k.ask for k in placed if k.ask), legless_pins(env, cut.spec.reference_plan)


def _missed(ref: Ref, ps: Sequence[tuple[Marker, Stand]], got: Sequence[Standing]) -> list[Finding]:
    """MARKER_UNPLACED for each end of a stub or copy that found no slot, and one for an arrow or star (R1488)."""
    lone = [_unplaced(m, k.ask, alone=kind_of(ref) in LONE_KINDS) for (m, _), k in zip(ps, got, strict=True) if k.marker is None and k.ask]
    return lone if kind_of(ref) in LONE_KINDS else lone[:1]


def _stood(m: Marker) -> Finding:
    """The finding of a marker that stands where it is for want of a clear slot: it names the marker and its page."""
    text = f"{_named(m)}: no free slot is left on its side of its page; it stands at its preferred place, where it meets other ink"
    return Finding("MARKER_STOOD_BLOCKED", text, m.page, f"{m.end.sym},{m.net}")


def _named(m: Marker) -> str:
    """The marker, its pin, its net and the conductor's far pins: how a marker finding names it."""
    far = f" for the conductor to {', '.join(f'{p.sym}/{p.pin}' for p in m.far)}" if m.far else ""
    return f"{m.kind} marker at {m.end.sym}/{m.end.pin} of net {m.net}{far}"


def _unplaced(m: Marker, ask: Demand, *, alone: bool) -> Finding:
    """The finding names the conductor, the unmet room demand, and what the drop costs: one end, or the whole pair (R1566)."""
    drop = "this end is dropped" if alone else "the whole pair is dropped, so no marker carries the conductor"
    text = f"{_named(m)}: no place on its page; "
    text += f"its room demand of {ask.room} G on side {ask.side} of {ask.owner} stays unmet, {drop}"
    return Finding("MARKER_UNPLACED", text, m.page, f"{m.end.sym},{m.net}")
