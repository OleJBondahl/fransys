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
from .clearance import WALLS, Keep, KeepKind, Own, own_end, room, texts_meet
from .errors import CoreError
from .geometry import inset, inside, marker_box, overlaps, tag_lines_of
from .hang_levels import staggered
from .net_keys import net_of_key
from .outputs import Demand, Marker
from .ref_kind import LONE_KINDS, kind_of, pin_led
from .row_extent import grid_up
from .stand_fit import Limits, fit, may_cross
from .text_ends import bundle_nets, end_stand, legless_pins, mark_env, pin_keeps, who
from .values import Box, Finding, RefKind, StandClass, g_text

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from .flow_values import CutResult
    from .outputs import Placements
    from .route_fixed import Fixed
    from .text_ends import MarkEnv, Stand
    from .values import Options, PinRef, PlacementProblem, Ref, RefEnd, Size

type Starts = frozenset[tuple[int, str, tuple[int, int]]]  # the (page, net, stand) of each marker before it steps


def _order(env: MarkEnv, ref: Ref, end: RefEnd) -> tuple[object, ...]:
    """The sort key of an end; an end with no pin, or an arrow end with no row, is refused."""
    if end.pin is None or (end.row is None and kind_of(ref) is RefKind.ARROW):
        what = "pin" if end.pin is None else "row"
        msg = f"marks: {who(ref)}: the end names no {what}; stage 4 fills RefEnd.row and pin"
        raise CoreError(msg)
    row = () if end.row is None else (end.row,)  # a stub or spilled tag stands in no row
    column = env.columns[end.column] if end.column else ()
    return end.page, row, column, env.ranks[end.pin.sym], natural_key(end.pin.pin)


def stand_ref(env: MarkEnv, ref: Ref) -> list[tuple[Marker, Stand]]:
    """One marker and its stand for each end of `ref`, in the order of its ends."""
    ends = sorted(ref.ends, key=lambda e: _order(env, ref, e))
    stands = [end_stand(env, ref, e, i) for i, e in enumerate(ends)]
    out = []
    for end, st in zip(ends, stands, strict=True):
        lines = tag_lines_of(env.options, len(ref.ends)) if kind_of(ref) is RefKind.TAG else 0
        mk = Marker(ref.net, kind_of(ref), end.page, st.x, st.y, st.end, st.orient, end.also, end.far, end.stand, st.span, lines=lines, ref=ref.id)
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
    """True for a marker a fixed wire arrives at from behind it: it moves only out on a lead (R879, `_slot`).

    A boundary stub has no such wire: a wire that ends at its stand and runs on under its box is the pin's own (R920).
    """
    at = (m.x, m.y)
    return any(k.kind == KeepKind.WIRE and any(own_end(at, e) for e in k.ends) and not _toward(k.box, at, st.side) for k in keeps.get(m.page, ()))


def _leads(m: Marker) -> bool:
    """True for a stub that stands at a leg or trunk end: fed, it may step out on a lead wire (NEXT-SLOT); a pin stand has its lead from the pin."""
    return m.kind is RefKind.STUB and m.stand is not StandClass.PIN


def _rises(k: Keep, st: Stand) -> bool:
    """True for a wire that runs out from the stand line on the marker's side: room given there only lengthens it."""
    return k.kind == KeepKind.WIRE and st.side in "NS" and k.box.y <= st.y <= k.box.y + k.box.h and _toward(k.box, (st.x, st.y), st.side)


def _lanes(m: Marker, st: Stand, keeps: Sequence[Keep], ctx: tuple[Options, frozenset[str], Starts]) -> tuple[tuple[str, tuple[int, int]], ...]:
    """The net and end of each other bundle wire that arrives at the stand line under the box of `m`: the lanes its span reaches (R4736).

    A lane above its own, or one that stops short, lies outside `lane_span` and is the lead of another marker; none is dropped.
    """
    options, bundle, starts = ctx
    box, axis = marker_box(m, options), 0 if st.side in "EW" else 1
    lo, hi = (box.y, box.y + box.h) if axis == 0 else (box.x, box.x + box.w)
    other = 1 - axis
    stands = [k for k in keeps if k.kind == KeepKind.MARKER]
    ends = [(k.owner, e) for k in keeps if k.kind == KeepKind.WIRE and k.owner in bundle and k.owner != m.net for e in k.ends]
    ends = [
        (net, e)
        for net, e in ends
        if (m.page, net, e) not in starts
        and not any(s.net == net and s.box.x <= e[0] <= s.box.x + s.box.w and s.box.y <= e[1] <= s.box.y + s.box.h for s in stands)
    ]
    return tuple(dict.fromkeys(c for c in ends if c[1][axis] == (m.x, m.y)[axis] and lo <= c[1][other] <= hi and c[1][other] != (m.x, m.y)[other]))


def _led(m: Marker, first: Marker, st: Stand, ctx: tuple[Sequence[Keep], Options, frozenset[str], Starts]) -> Marker:
    """`m` stepped out from its stand `first`: it carries the stand and each further lane that ends there, for a lead each (NEXT-SLOT, R4736)."""
    here, options, bundle, starts = ctx
    return replace(m, leads=((m.net, (first.x, first.y)), *_lanes(first, st, here, (options, bundle, starts))))


def _room(m: Marker, st: Stand, options: Options) -> Demand:
    """The room on the marker's side of its owner that holds its drawn box: its reach from the stand and the label gap (layout-0559).

    The room is a vertical reach: a marker beside its end (E, W) asks above, as every room did before R1961.
    """
    box = marker_box(m, options, drawn=True)
    ask = Demand("", 0, max(st.y - box.y, box.y + box.h - st.y, 0) + options.label_gap, m.end.sym)
    return replace(ask, side=st.side) if st.side in "NS" else ask  # E and W take Demand.side's default


def _lead_hit(m: Marker, st: Stand, options: Options, keeps: Sequence[Keep], mine: frozenset[str]) -> tuple[Keep, ...]:
    """The bodies, anchors, markers and foreign wires each lead of `m` passes, runs along or ends on (R2282, R4767, R4793).

    Its own pin symbol's body is not one of them; its anchors are, as `route_guard` refuses them too.
    """
    walls = [k for k in keeps if k.kind in WALLS]
    at = marker_box(replace(m, x=st.x, y=st.y), options)  # the marker on it is the one stepped off (R6683)
    hits: list[Keep] = []
    for net, (x, y) in m.leads or ((m.net, (st.x, st.y)),):
        end = (x + m.x - st.x, y + m.y - st.y)
        lead = Box(min(x, end[0]), min(y, end[1]), abs(end[0] - x), abs(end[1] - y))
        wires = [k for k in keeps if k.kind == KeepKind.WIRE and lead.w + lead.h]  # no lead, no wire to refuse
        hits += room(lead, [k for k in walls if k.kind == KeepKind.BODY and k.owner != m.end.sym], own=Own(wire=(((x, y), end), {})))
        hits += room(lead, [k for k in walls if k.kind != KeepKind.BODY], edge="open") if lead.w + lead.h else ()
        hits += (k for k in keeps if k.kind == KeepKind.MARKER and overlaps(lead, k.box) and not overlaps(at, k.box))
        hits += (k for k in wires if not may_cross(lead, end, (k,), mine | {net}, options.wiring_grid))
    return tuple(hits)


class Standing(NamedTuple):
    """Where a marker stands (None: nowhere) and the room it asks for (None: none)."""

    marker: Marker | None
    ask: Demand | None


def _owners(m: Marker, own: Mapping[str, frozenset[str]]) -> tuple[frozenset[str], frozenset[str]]:
    """The nets and symbols a marker's box may meet, and those of a sibling fan: exempt beside the box, never under it (R1063, R1104)."""
    owner = own.get(m.net, frozenset()) | own.get(m.end.sym, frozenset()) | {m.end.sym}  # a marker of any kind stands on its own unit's frame line
    return owner, frozenset({m.net, net_of_key(m.net), m.end.sym})


def _open(m: Marker, options: Options, hit: Sequence[Keep], seen: Sequence[Keep], mine: frozenset[str]) -> bool:
    """True when the slot holds the marker: it hits no keep, and its box lies on no foreign wire (R4767)."""
    drawn = marker_box(m, options, drawn=True)
    return not hit and not any(k.kind == KeepKind.TEXT and texts_meet(drawn, k.box) for k in seen) and not _on_wire(m, options, seen, mine)


def _on_wire(m: Marker, options: Options, seen: Sequence[Keep], mine: frozenset[str]) -> bool:
    """True when the marker's box lies on a foreign wire, a sibling lane included (R4767)."""
    return bool(room(inset(marker_box(m, options)), [k for k in seen if k.kind == KeepKind.WIRE], own=Own(mine)))


def _stride(m: Marker, st: Stand, options: Options, seen: Sequence[Keep], step: int) -> int:
    """The way on to the next slot: just past the nearest text, marker or wire edge its drawn box meets, on the grid, at most a step (R4237)."""
    box = marker_box(m, options, drawn=True)
    hit = [k.box for k in seen if k.kind in (KeepKind.TEXT, KeepKind.MARKER, KeepKind.WIRE) and overlaps(box, k.box)]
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
    return (
        m if all(k.kind in options.marker_moved for k in fit(marker_box(m, options), seen, Own(owner, end=(m.x, m.y)), None, m.end) or ()) else None
    )


def _marker_only(drawn: Box, hit: Sequence[Keep]) -> bool:
    """True when the box lies on another marker alone, a wire at most near it: a fed marker with a pin lead then steps out on it."""
    return any(k.kind == KeepKind.MARKER for k in hit) and all(k.kind == KeepKind.MARKER or not overlaps(drawn, k.box) for k in hit)


def _floor(m: Marker, st: Stand, options: Options, area: Size, ask: Marker | None = None) -> Standing:
    """The marker stands where it is while its drawn box is inside the page (R2411); `ask` sizes the room Demand (none: no Demand)."""
    if inside(marker_box(m, options, drawn=True), area):
        return Standing(m, None if ask is None else _room(ask, st, options))
    return Standing(None, _room(ask or m, st, options))


def _hit(m: Marker, st: Stand, page: tuple[Options, Size], seen: tuple[Sequence[Keep], frozenset[str]]) -> tuple[Keep, ...] | None:
    """The keeps the marker's box at its slot hits; None: it leaves the page or its row band."""
    options, area = page
    limits = Limits(area, st.band)._replace(drawn=marker_box(m, options, drawn=True))
    return fit(marker_box(m, options), seen[0], Own(seen[1], end=(m.x, m.y)), limits, m.end)


def _past_wires(cure: Marker | None, st: Stand, step: int, ctx: tuple[Options, Size, Sequence[Keep], tuple[frozenset[str], ...]]) -> Marker | None:
    """The first slot past every foreign wire from `cure`, as no room moves a wire; `cure` itself unless that slot is clear (R6689, R6728)."""
    options, area, seen, (owner, mine) = ctx
    far = cure
    while far and _on_wire(far, options, seen, mine) and inside(marker_box(far, options), area):
        far = _moved(far, st, 1, _stride(far, st, options, seen, step))
    hit = None if far is None else _hit(far, replace(st, band=None), (options, area), (seen, owner))
    return far if far and hit is not None and _open(far, options, hit or _lead_hit(far, st, options, seen, mine), seen, mine) else cure


def _unwalked(m: Marker, st: Stand, page: tuple[Options, Size]) -> Standing | None:
    """The standing of a marker that takes no walk, else `None`: a mating stub stays at its port, a lane end with no stand asks room."""
    options, area = page
    if st.mating:
        return _floor(m, st, options, area)
    if not st.stood:  # the lane end found no stand at placement: no room (layout-0507)
        return Standing(None, _room(m, st, options))
    return None


def _slot(
    m: Marker, st: Stand, step: int, ctx: tuple[Options, Size, Mapping[int, Sequence[Keep]], tuple[Mapping[str, frozenset[str]], Starts]]
) -> Standing:
    """The first slot from `m` outward on the page and clear of other nets' pins and lead ends (R845); a stub steps out along its side (R920).

    None clear: the first in clear margins only stands,
    else `m` while its box is inside the page (R2411, R6704.1); room: a cure that fits without it, past a foreign wire if clear (R4247, R7101).
    """
    options, area, keeps, (own, starts) = ctx
    here = keeps.get(m.page, ())
    seen = [k for k in here if k.kind not in (KeepKind.FOOTPRINT, KeepKind.BODY)]  # the stand itself is as the placement left it
    owner, mine = _owners(m, own)
    fed, first, cure, spare = _fed(m, st, keeps), m, None, None
    if (unwalked := _unwalked(m, st, (options, area))) is not None:
        return unwalked
    while (hit := _hit(m, st, (options, area), (seen, owner))) is not None:
        # a fed stub steps out on a lead; a pin stand has its own (NEXT-SLOT)
        to = _led(m, first, st, (here, options, owner, starts)) if fed and _leads(m) and m != first else m
        if _open(m, options, hit or _lead_hit(to, st, options, here, mine), seen, frozenset({m.end.sym})):
            return Standing(to, None)
        if fed and not _leads(m) and not (pin_led(m.kind, m.stand) and _marker_only(marker_box(m, options, drawn=True), hit)):  # it stands (R2210)
            return _floor(first, st, options, area)
        cure = _cure(cure, m, options, seen, owner)
        spare = spare or _spare(to, m, st, hit, (options, here, seen, mine))
        m, seen = _moved(m, st, 1, _stride(m, st, options, seen, step)), here
    slots = (first, spare, _past_wires(_cure(cure, m, options, seen, owner), st, step, (options, area, seen, (owner, mine))))
    return _none_clear(slots, st, (options, area, seen, owner))


def _spare(
    to: Marker, m: Marker, st: Stand, hit: Sequence[Keep], ctx: tuple[Options, Sequence[Keep], Sequence[Keep], frozenset[str]]
) -> Marker | None:
    """`to`, the marker of slot `m`, when that slot touches no drawn thing: only clear margins (R6704.1, R6914)."""
    options, here, seen, mine = ctx
    ink = [k for k in hit if k.kind not in (KeepKind.FOOTPRINT, KeepKind.KEEPOUT)]
    return to if _open(m, options, ink, seen, mine) and not _lead_hit(to, st, options, here, mine) else None


def _none_clear(slots: tuple[Marker, Marker | None, Marker | None], st: Stand, ctx: tuple[Options, Size, Sequence[Keep], frozenset[str]]) -> Standing:
    """The stand when no slot is clear: the spare slot, else the first; its room is sized from the cure (R4247, R6728, layout-0656)."""
    (first, spare, cure), (options, area, seen, owner) = slots, ctx
    risen = any(_rises(k, st) for k in _hit(first, st, (options, area), (seen, owner)) or ())  # no room takes the first slot's way past it
    clear = (
        not risen and cure is not None and fit(marker_box(cure, options), seen, Own(owner, end=(cure.x, cure.y)), None, cure.end) == ()
    )  # R4247: clear slot stays
    box = marker_box(spare or first, options, drawn=True)
    inked = any(k.kind == KeepKind.BODY and overlaps(box, k.box) for k in seen)  # it would stand on a symbol: the room is asked
    return _floor(spare or first, st, options, area, cure or first if clear or cure is None or inked else None)  # else needing room asks none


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
        options.wiring_grid,
    )
    stood = {pg: list(ks) for pg, ks in keeps.items()}
    starts = frozenset((m.page, m.net, (m.x, m.y)) for m, _ in pairs)  # a lane whose own marker stands at its end is no other marker's lead
    out: dict[int, Standing] = {}
    for i in sorted(range(len(pairs)), key=lambda i: not (_fed(*pairs[i], keeps) and not _leads(pairs[i][0]))):  # markers that cannot move go first
        (m, st), (lv, step) = pairs[i], got[i]
        put = _slot(_moved(m, st, 0 if st.mating or _fed(m, st, keeps) else lv, step), st, step, (options, area, stood, (own, starts)))
        if st.aside and (at := put.marker) is not None and (at.x, at.y) != (st.x, st.y):  # stepped out from a sibling stand: a lead from it
            put = put._replace(marker=replace(at, leads=((at.net, (st.x, st.y)),)))
        out[i] = put
        if placed := put.marker:  # a placed box is a keep for every marker after it, owned by its marker, not its net (KI-1006, R4030, R4676)
            owner = f"{placed.net}@{placed.end.sym}.{placed.end.pin}/{placed.x},{placed.y}"
            stood.setdefault(placed.page, []).append(Keep("", marker_box(placed, options, drawn=True), KeepKind.MARKER, owner, placed.net))
    return [out[i] for i in range(len(pairs))]


def _all_keeps(env: MarkEnv, placement: Placements, problem: PlacementProblem, options: Options, fixed: Mapping[int, Fixed]) -> dict[int, list[Keep]]:
    """Every page's keeps a marker clears: pins, fixed wires, the labels that stand, unit frames and anchor outlines."""
    pins = pin_keeps(env)
    anchored, _ = anchor_pages(placement, problem, options)
    out = {}
    for pg in placement.pages:
        pair = fixed.get(pg.page)
        wires, labels = (pair.trunks.wires, pair.labels) if pair else ((), ())
        stood = page_keeps(pg, Stood((), anchored, placement.outlines, wires, labels), problem, options, MARKED)
        texts = [Keep("", t, KeepKind.TEXT, p.sym) for p in pg.placed for t in p.texts]
        out[pg.page] = [*pins.get(pg.page, []), *stood, *texts]
    return out


def placed_marks(
    cut: CutResult, placement: Placements, problem: PlacementProblem, options: Options, fixed: Mapping[int, Fixed]
) -> tuple[tuple[Marker, ...], tuple[Finding, ...], tuple[Demand, ...], tuple[PinRef, ...]]:
    """The markers inside the page, REFERENCE_UNPLACED for each other and the room Demand of each (layout-0559).

    A slot on a fixed wire is refused as on another net's pin (R872).
    A pair (not a stub) keeps all its ends or none and raises one REFERENCE_UNPLACED: an arrow, a tag or a star (R1488, R1566).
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
    return tuple(kept), tuple(missed), tuple(k.ask for k in placed if k.ask), legless_pins(env, cut.spec.reference_plan)


def _missed(ref: Ref, ps: Sequence[tuple[Marker, Stand]], got: Sequence[Standing]) -> list[Finding]:
    """REFERENCE_UNPLACED for each end of a stub that found no slot, and one for an arrow or star (R1488)."""
    lone = [_unplaced(m, k.ask) for (m, _), k in zip(ps, got, strict=True) if k.marker is None and k.ask]
    return lone if kind_of(ref) in LONE_KINDS else lone[:1]


def _named(m: Marker) -> str:
    """The marker, its pin, its net and the conductor's far pins: how a marker finding names it."""
    far = f" for the conductor to {', '.join(f'{p.sym}/{p.pin}' for p in m.far)}" if m.far else ""
    return f"{m.kind} reference at {m.end.sym}/{m.end.pin} of net {m.net}{far}"


def _unplaced(m: Marker, ask: Demand) -> Finding:
    """The finding names the conductor and the room demand that no pass could grant (R1566)."""
    text = f"{_named(m)}: no place on its page; its room demand of {g_text(ask.room)} G on side {ask.side} of {ask.owner} stays unmet"
    return Finding("REFERENCE_UNPLACED", text, m.page, f"{m.end.sym},{m.net}")
