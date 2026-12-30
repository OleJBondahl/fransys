"""Stage 6b: a page's labels, stood after its fixed wires and before its A* round (LABEL-LADDER, layout-0515).

A label that is blocked at every candidate hands the least-cost rung that growing its owner's frame frees
to its owner's footprint as a demand (R1831): widen cuts again, a limited number of times per label;
one still blocked after that is a LABEL_NO_ROOM finding.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import replace
from functools import partial, reduce
from typing import TYPE_CHECKING, cast

from .anchors import Stood, anchor_leads, page_keeps, wire_keeps
from .annex import crowded, off_wires, place_labels, reseat_labels, split_ink, stood_at, text_keeps, title_clear
from .clearance import KeepKind
from .errors import CoreError
from .geometry import around, contains, inside, overlaps, shift, union
from .outline import grown, outline_keeps, unit_hulls
from .outputs import Demand, Placements
from .route_runs import alone_annexes, lined_annexes, named
from .row_extent import grid_out
from .sides import SIDE_STEP
from .values import Box

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

    from .annex_values import Annex, AnnexBox
    from .clearance import Keep
    from .outputs import CoreLayout, Outline, PagePlacement, Wire
    from .route_env import RouteEnv
    from .sym_values import Turned
    from .values import Finding, Options, OutlineRoom, PlacementProblem, Side


def _need(env: RouteEnv, annex: Annex, *, left: bool | None = None) -> Demand | None:
    """The tracks the gap beside the owner's column holds for the box: the label's width (T6); with `left`, one more on that side."""
    col = next((c for c in env.columns if any(cell.sym == annex.owner for lane in c.lanes for cell in lane.cells)), None)
    if col is None:
        return None
    gap = next((g for x in ((False, True) if left is None else (left,)) for g in env.gaps if (g.right if x else g.left) == col.id), None)
    if gap is None:
        return None
    more = -(-(annex.size.w + env.options.label_gap) // env.options.wiring_grid) if left is None else 1
    return Demand(gap.id, max(gap.tracks, 1) + more)


def _grown(g: Box | None, rooms: Mapping[str, int], box: Box | None, step: int) -> Box | None:
    for side in rooms:
        if side not in ("N", "S"):
            msg = f"a room demand on side {side!r}: only N and S rooms grow a footprint"
            raise CoreError(msg)
    g = g and (union(g, box) if box else g)
    north, south = rooms.get("N", 0), rooms.get("S", 0)
    return g and grid_out(Box(g.x, g.y - north, g.w, g.h + north + south), step)


def _held(view: Turned, rooms: Mapping[str, int], box: Box | None, step: int) -> Turned:
    """The view whose footprints also hold `box` (relative to the origin) and each side's room in G (R1831, R1961)."""
    bare = _held(view.bare or view, {}, box, step) if view.bare or any(rooms.values()) else None
    return replace(view, footprint=_grown(view.footprint, rooms, box, step), row_footprint=_grown(view.row_footprint, rooms, box, step), bare=bare)


def _past_frame(d: Demand, held: Box | None, step: int) -> int:
    """`d.drop`, longer by what a frame member's frame reaches past the name room, plus a step: the drop clears it."""
    if not (d.box and held and held != d.box):
        return d.drop
    below = SIDE_STEP[cast("Side", d.side)][1] > 0
    return d.drop + step + (held.y + held.h - d.box.y - d.box.h if below else d.box.y - held.y)


def roomed(problem: PlacementProblem, needs: Iterable[Demand], step: int, room: OutlineRoom | None = None) -> PlacementProblem:
    """`problem` whose owners of the room and rung demands hold that box and room: a footprint is a keep-out, so the solve clears it.

    A frame member holds its box with the frame's room around it (`outline.grown`), so its grown frame keeps off the label and its title (TP3).
    """
    members = frozenset().union(*(m for _, m in problem.hints.frames)) if room else frozenset()
    ask: dict[str, tuple[dict[str, int], Box | None]] = {}
    drops: dict[str, dict[str, int]] = {}
    for d in needs:
        if d.owner and (d.room or d.box):
            rooms, box = ask.get(d.owner, ({}, None))
            rooms[d.side] = max(rooms.get(d.side, 0), d.room)
            held = grown(d.box, room, step) if room and d.box and d.owner in members else d.box
            if d.drop:
                side = drops.setdefault(d.owner, {})
                side[d.side] = max(side.get(d.side, 0), _past_frame(d, held, step))
            ask[d.owner] = (rooms, held if box is None or held is None else union(box, held))
    if not ask:
        return problem
    fits = {s.id: {o: _held(v, *ask[s.id], step) for o, v in s.views.items()} for s in problem.symbols if s.id in ask}
    held_drops = {s.id: {**s.drop, **{k: max(v, s.drop.get(k, 0)) for k, v in drops.get(s.id, {}).items()}} for s in problem.symbols}
    return replace(
        problem, symbols=tuple(replace(s, views=fits[s.id], drop=frozendict(held_drops[s.id])) if s.id in fits else s for s in problem.symbols)
    )


_STANDING = (KeepKind.MARKER, KeepKind.ANCHOR, KeepKind.HANGING, KeepKind.KEEPOUT, KeepKind.BODY, KeepKind.OUTLINE, KeepKind.WIRE)


def _final_keeps(layout: CoreLayout, pg: PagePlacement, problem: PlacementProblem, options: Options) -> tuple[Keep, ...]:
    """What stands on page `pg` of a finished `layout`, its labels apart: the ledger with the routed and anchor wires (TP1)."""
    notes = layout.annotations
    wires = (w for p in layout.routes.pages if p.page == pg.page for w in p.wires)
    leads = (w for w in anchor_leads(notes.anchored) if w.page == pg.page)
    stood = Stood(notes.markers, notes.anchored, notes.outlines, (*wires, *leads))
    return page_keeps(pg, stood, problem, options, _STANDING)


def stood_again(layout: CoreLayout, problem: PlacementProblem, sized: PlacementProblem, options: Options) -> CoreLayout | None:
    """`layout`, laid of `problem`, with each label `sized` sizes anew standing again alone at its spot; None when one meets something.

    Only the labels' boxes move: symbols and wires stand (R6802).
    """
    boxes = list(layout.annotations.annexes)
    drawn = Counter(p.sym for pg in layout.placement.pages for p in pg.placed)
    repeated = {s for s, times in drawn.items() if times > 1}
    old, fresh = lined_annexes(problem.annexes, repeated), lined_annexes(sized.annexes, repeated)
    for pg in layout.placement.pages:
        was, now = alone_annexes(old, pg.runs), alone_annexes(fresh, pg.runs)
        grown = {new.owner: (old, new) for old, new in zip(was, now, strict=True) if old != new}
        placed = {p.sym: p for p in pg.placed}
        here = [i for i, a in enumerate(boxes) if a.page == pg.page]
        keeps = _final_keeps(layout, pg, problem, options) if any(boxes[i].owner in grown for i in here) else ()
        for i in (i for i in here if boxes[i].owner in grown):
            others = text_keeps(boxes[j] for j in here if j != i)
            moved = stood_at(grown[boxes[i].owner], placed[boxes[i].owner], boxes[i], (*keeps, *others), layout.area)
            if moved is None:
                return None
            boxes[i] = moved
    return replace(layout, annotations=replace(layout.annotations, annexes=tuple(boxes)))


def _by_height(frame: Outline, pg: PagePlacement, problem: PlacementProblem, options: Options, tags: Sequence[AnnexBox]) -> list[Outline]:
    mine = [p for p in pg.placed if p.sym in dict(problem.hints.frames)[frame.key] and contains(frame.box, p.body)]
    levels = [(frame.key, frozenset(p.sym for p in mine if p.footprint.y == y)) for y in dict.fromkeys(p.footprint.y for p in mine)]
    made, found = unit_hulls(Placements((pg,)), replace(problem, hints=replace(problem.hints, frames=tuple(levels))), options)
    parts: list[Outline] = []
    near = [t for t in tags if t.page == pg.page]
    room = cast("OutlineRoom", options.outline)  # a frame stands, so there is one
    for o in made if len(levels) > 1 and not found else ():
        held = {p.sym for p in mine if contains(o.box, p.body)}
        held |= {r.strip for r in pg.runs if held.issuperset(r.members)}  # a strip tag is its terminals'
        box = reduce(union, (grid_out(around(t.box, room.margin), options.wiring_grid) for t in near if t.owner in held), o.box)
        if not inside(box, problem.area, edge="closed") or any(overlaps(box, p.footprint) for p in pg.placed if p.sym not in held):
            return []
        parts.append(replace(o, box=box, label=shift(room.label_of(frame.key), box.x, box.y)))
    return parts


def titled(layout: CoreLayout, problem: PlacementProblem, options: Options) -> CoreLayout:
    """`layout` with each frame's lines and title off the routed wires where the page allows: moved (`title_clear`), else one per height (R7427)."""
    frames = dict(problem.hints.frames)
    outlines = list(layout.annotations.outlines)
    for i, frame in enumerate(layout.annotations.outlines):
        pg = next(p for p in layout.placement.pages if p.page == frame.page)
        rest = replace(layout, annotations=replace(layout.annotations, outlines=(*outlines[:i], *outlines[i + 1 :])))
        labels = text_keeps(a for a in layout.annotations.annexes if a.page == frame.page)
        foreign = [p.footprint for p in pg.placed if p.sym not in frames[frame.key]]
        keeps = (*_final_keeps(rest, pg, problem, options), *labels)
        own = frames[frame.key] | {r.strip for r in pg.runs if frames[frame.key].issuperset(r.members)}  # a strip tag is its terminals'
        clear = partial(title_clear, keeps=keeps, foreign=foreign, on=(layout.area, options.label_gap, options.wiring_grid, own))
        off = partial(off_wires, ink=split_ink(keeps), foreign=foreign, on=(layout.area, options.wiring_grid, own))
        outlines[i] = clear(frame)
        cut = [clear(o) for o in _by_height(frame, pg, problem, options, layout.annotations.annexes) if off(outlines[i]) != outlines[i]]
        if cut == [*map(off, cut)] != [] and not any(overlaps(k.box, t.box) for k in outline_keeps(cut, options.outline, pg.page) for t in labels):
            outlines[i], *outlines[len(outlines) :] = [replace(o, run=frame.run + n * (1 + max(a.run for a in outlines))) for n, o in enumerate(cut)]
    return replace(layout, annotations=replace(layout.annotations, outlines=tuple(outlines)))


def page_labels(env: RouteEnv, wires: Sequence[Wire]) -> tuple[tuple[AnnexBox, ...], tuple[Keep, ...], tuple[Finding, ...], tuple[Demand, ...]]:
    """The page's labels, the keeps of those that stand, LABEL_NO_ROOM for the others and their demands on the gaps."""
    if not env.annexes:
        return (), (), (), ()
    keeps = (*env.ledger, *wire_keeps([*wires, *env.anchor_leads]))
    placed = {**env.placed, **{k: p for k, (_, p) in env.runs.items()}}
    on = (env.page, env.area, env.options.label_gap, env.options.label_moves, env.options.outline)
    labels, found, blocked = named(env.runs, *place_labels(env.annexes, placed, keeps, on, env.labels))
    standing = text_keeps(a for i, a in enumerate(labels) if i not in blocked)
    gaps = (_need(env, replace(a, owner=env.runs[a.owner][1].sym) if a.owner in env.runs else a) for a in (env.annexes[i] for i in blocked))
    beside = {(a.owner, x): d for a in env.annexes if a.owner not in env.runs for x in (False, True) if (d := _need(env, a, left=x))}
    asked = crowded(env.annexes, placed, keeps, (env.area, env.options.label_gap, env.runs, beside), labels)
    return tuple(labels), standing, tuple(found), (*blocked.values(), *asked, *(d for d in gaps if d))


def seated(env: RouteEnv, wires: Sequence[Wire], labels: tuple[AnnexBox, ...]) -> tuple[AnnexBox, ...]:
    """`labels` once the page is routed: one that reads as another's moves clear of the final wires; a run's strip tag stays (LABEL-LADDER)."""
    if not env.annexes:
        return labels
    keeps = (*env.ledger, *wire_keeps([*wires, *env.anchor_leads]))
    placed = {**env.placed, **{k: p for k, (_, p) in env.runs.items()}}
    return reseat_labels(env.annexes, placed, keeps, (env.area, env.options.label_gap, env.runs), labels)
