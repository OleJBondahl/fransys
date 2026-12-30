"""A padded bounding box around boxes, and the unit frames built on it: hulls, room findings, keeps (layout-0300, R900)."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from .clearance import Keep, KeepKind, room
from .errors import CoreError
from .geometry import around, contains, inside, overlaps, row_of
from .outputs import Outline
from .row_extent import grid_out
from .values import Box, Finding

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from .outputs import PagePlacement, Placed, Placements
    from .sym_values import Turned
    from .values import Options, Orientation, OutlineRoom, PinRef, PlacementProblem


FRAME_HALF = 1  # a frame line's half-width: the line is drawn this far each side of its box edge


def outline_hull(boxes: Sequence[Box], margin: int) -> Box:
    """The smallest box holding every box, grown by margin on all four sides.

    The caller passes a margin on its grid.
    """
    if not boxes:
        msg = "outline_hull: no boxes; pass at least one box to outline"
        raise CoreError(msg)
    if margin < 0:
        msg = f"outline_hull: margin {margin} is negative; pass 0 or more"
        raise CoreError(msg)
    x0 = min(b.x for b in boxes) - margin
    y0 = min(b.y for b in boxes) - margin
    x1 = max(b.x + b.w for b in boxes) + margin
    y1 = max(b.y + b.h for b in boxes) + margin
    return Box(x0, y0, x1 - x0, y1 - y0)


def titled_hull(content: Sequence[Box], room: OutlineRoom, key: str) -> Box:
    """The hull of the members' rooms (`framed` gave each its margin and label room), widened to its title's label box and the least size (R900)."""
    hull = outline_hull(content, 0)
    label = room.label_of(key)
    return Box(hull.x, hull.y, max(hull.w, label.x + label.w, room.least.w), max(hull.h, room.least.h))


def margined(box: Box | None, room: OutlineRoom) -> Box | None:
    """`box` with the margin on every side and the label room above, as drawn."""
    top = room.label.y + room.label.h
    return box and Box(box.x - room.margin, box.y - top, box.w + 2 * room.margin, box.h + top + room.margin)


def foot_spots(outline: Outline, gap: int, solids: Sequence[Keep]) -> list[tuple[Box, int]]:
    """The title at the frame's foot, with each sink of the bottom edge to try; none under a mating edge (R7544).

    The sinks: none, and `gap` past each solid the title meets there.
    """
    if outline.mating is not None:
        return []
    foot = replace(outline.label, y=2 * outline.box.y + outline.box.h - outline.label.y - outline.label.h)
    return [(foot, r) for r in {0} | {k.box.y + k.box.h + gap - foot.y for k in solids if overlaps(k.box, foot)}]


def _unshared(keeps: Sequence[Keep], box: Box) -> list[Keep]:
    """`keeps` without the frame lines that `box` already shares as a side: a rise runs along them (R7432)."""
    left, right = box.x + 2 * FRAME_HALF, box.x + box.w - 2 * FRAME_HALF
    return [k for k in keeps if not (k.kind == KeepKind.OUTLINE and room(box, (k,)) and (k.box.x >= right or k.box.x + k.box.w <= left))]


def _padded(box: Box, step: int) -> Box:
    """`box` with `step` more above and below: a footprint stands one grid line off its frame; a negative `step` takes it off."""
    return Box(box.x, box.y - step, box.w, box.h + 2 * step)


def grown(box: Box | None, room: OutlineRoom, step: int) -> Box | None:
    """`margined` grown outward to whole `step` cells (R5646): a footprint is whole cells."""
    held = margined(box, room)
    return held and grid_out(_padded(held, step), step)


def _alone(shown: Turned, room: OutlineRoom, keys: Sequence[str], step: int) -> Turned:
    """`shown` with each footprint as wide and high as a frame around it alone, for each frame of `keys`."""
    boxes = [shown.footprint, shown.row_footprint]
    for key in keys:
        boxes = [box and grid_out(titled_hull((box,), room, key), step) for box in boxes]
    return replace(shown, footprint=boxes[0], row_footprint=boxes[1], bare=shown.bare and _alone(shown.bare, room, keys, step))


def widened(problem: PlacementProblem, found: Sequence[Finding], options: Options) -> PlacementProblem:
    """`problem` with each member of the frames `found` names roomless as wide and high as a frame around it alone; itself when none grows."""
    if (room := options.outline) is None:
        return problem
    step = options.wiring_grid
    keys = {f.subject for f in found if f.code == "OUTLINE_NO_ROOM"}
    held: dict[str, list[str]] = {}
    for key, members in problem.hints.frames:
        for member in members if key in keys else ():
            held.setdefault(member, []).append(key)

    symbols = tuple(
        replace(s, views={o: _alone(v, room, held[s.id], step) for o, v in s.views.items()}) if s.id in held else s for s in problem.symbols
    )
    return problem if symbols == problem.symbols else replace(problem, symbols=symbols)


def _held(view: Turned, room: OutlineRoom, step: int, extra: int) -> Turned:
    """A member's view, its bare one too, each footprint with its frame's room and `extra` below it."""
    fits = [grown(box, room, step) for box in (view.footprint, view.row_footprint)]
    low, row = (fit and grid_out(replace(fit, h=fit.h + extra), step) for fit in fits)
    return replace(view, footprint=low, row_footprint=row, bare=view.bare and _held(view.bare, room, step, extra))


def _past_pins(drop: Mapping[str, int], views: Mapping[Orientation, Turned]) -> frozendict[str, int]:
    """`drop`, no shorter than a pin's reach to its footprint: a trunk past a frame member stands outside its frame's lines."""
    held = dict(drop)
    for v in views.values():
        for p in v.pins:
            reach = {"N": p.dy - v.footprint.y, "S": v.footprint.y + v.footprint.h - p.dy}
            if p.side in reach:
                held[p.side] = max(held.get(p.side, 0), reach[p.side])
    return frozendict(held)


def framed(problem: PlacementProblem, options: Options) -> PlacementProblem:
    """`problem` whose frame members hold the room their frame needs: the margin on every side and the label room above (R1269).

    A footprint is a keep-out, so the pack, the y solve and the cut stand every other box off the frame by construction.
    """
    room = options.outline
    if room is None:
        return problem
    step = options.wiring_grid
    members = frozenset().union(*(m for _, m in problem.hints.frames))
    mated = {inner.sym for inner, _ in problem.facts.touching}
    below = room.label.y + room.label.h  # a mated member's title stands on the far side, above or below (UNIT-OUTLINE)
    fits = {
        s.id: {o: _held(v, room, step, extra) for o, v in s.views.items()}
        for s in problem.symbols
        if s.id in members
        for extra in [below if s.id in mated else 0]
    }
    return replace(
        problem, symbols=tuple(replace(s, views=fits[s.id], drop=_past_pins(s.drop, fits[s.id])) if s.id in fits else s for s in problem.symbols)
    )


def _runs(members: Sequence[Box], foreign: Sequence[Box], met: Sequence[tuple[PinRef, Placed, Placed]], lab: Box) -> list[list[Box]]:
    """The members of one row band in x order, each joining the first run whose frame as drawn `_holds` them (R1106, R7400, R7488).

    The first such run, not the last: at an x tie the last run can be another row's, and a member that fits an earlier run would frame twice.
    """
    runs: list[list[Box]] = []
    for box in sorted(members, key=lambda b: (b.x, b.y)):
        fit = next((r for r in runs if _holds([*r, box], [*foreign, *(m for o in runs if o is not r for m in o)], met, lab)), None)
        if fit is None:
            runs.append([box])
        else:
            fit.append(box)
    return runs


def _holds(run: Sequence[Box], strange: Sequence[Box], met: Sequence[tuple[PinRef, Placed, Placed]], lab: Box) -> bool:
    """Whether the frame of `run`, its mating edge included, holds no box of `strange` and its line runs on no member with no plug."""
    frame = _mating_edge(outline_hull(run, 0), met, lab)[0]
    bare = (m for m in run if not any(overlaps(m, own.body) for _, own, _ in met))
    return not any(overlaps(frame, b) for b in strange) and all(contains(frame, m) for m in bare)


def _mating_edge(box: Box, met: Sequence[tuple[PinRef, Placed, Placed]], lab: Box) -> tuple[Box, int, int | None]:
    """`box` with its edge on a touching member's mating side on that member's body, the title's y on the far side, and which side it is."""
    shared = [(own.body, plug.body) for _, own, plug in met if overlaps(box, own.body)]
    if not shared:
        return box, box.y + lab.y, None
    if shared[0][1].y < shared[0][0].y:  # the plug is above: the top edge is the body's, the title is at the foot
        top = min(b.y for b, _ in shared)
        return Box(box.x, top, box.w, box.y + box.h - top), box.y + box.h - lab.y - lab.h, 0
    return Box(box.x, box.y, box.w, max(b.y + b.h for b, _ in shared) - box.y), box.y + lab.y, 1


def _unit_frames(
    page: PagePlacement,
    frame: tuple[str, frozenset[str]],
    problem: PlacementProblem,
    on: tuple[OutlineRoom, int],
    into: tuple[list[Outline], list[Finding]],
) -> None:
    """The frames of one unit on `page` into `into`; a touching member's plug may meet its frame's mating edge (UNIT-OUTLINE)."""
    (unit, members), (room, step) = frame, on
    at = {p.sym: p for p in page.placed}
    met = [(i, at[i.sym], at[o.sym]) for i, o in problem.facts.touching if i.sym in members and i.sym in at and o.sym in at]
    plugs = {p.sym for _, _, p in met}
    foreign = [p.body if p.sym in plugs else p.footprint for p in page.placed if p.sym not in members]
    mine = [(row_of(page.bands, p.body.y + p.body.h // 2), _padded(p.footprint, -step)) for p in page.placed if p.sym in members]
    lab = room.label_of(unit)
    runs = [r for band in range(-1, len(page.bands)) for r in _runs([f for b, f in mine if b == band], foreign, met, lab)]
    for run, boxes in enumerate(runs):
        box, title_y, side = _mating_edge(titled_hull(boxes, room, unit), met, lab)
        if inside(box, problem.area, edge="closed") and not any(overlaps(box, f) for f in foreign):
            into[0].append(Outline(unit, page.page, box, run, Box(box.x + lab.x, title_y, lab.w, lab.h), side))
        else:
            into[1].append(Finding("OUTLINE_NO_ROOM", f"unit {unit}: no room for its frame", page.page, unit))


def unit_hulls(placement: Placements, problem: PlacementProblem, options: Options) -> tuple[tuple[Outline, ...], tuple[Finding, ...]]:
    """One frame per run of a unit's members on a page, and OUTLINE_NO_ROOM for each run that has no room (R900, R1106).

    A frame never holds a non-member: a unit drawn in parts gets one frame per part, and no part spans two row bands.
    A run that leaves the content box or has a footprint beside it too close is named, never shrunk. The members come from `Hints.frames`.
    """
    room = options.outline
    if room is None:
        return (), ()
    out: list[Outline] = []
    found: list[Finding] = []
    for page in placement.pages:
        for unit, members in problem.hints.frames:
            _unit_frames(page, (unit, members), problem, (room, options.wiring_grid), (out, found))
    return tuple(out), tuple(found)


def _uncovered(edge: Box, bodies: Sequence[Box]) -> list[Box]:
    """`edge` in the pieces no body covers: a plug meets the mating edge, and a text stands off the rest of it."""
    pieces: list[Box] = [edge]
    for body in (b for b in bodies if overlaps(edge, b)):
        ends = [(p, x0, x1) for p in pieces for x0, x1 in ((p.x, min(p.x + p.w, body.x)), (max(p.x, body.x + body.w), p.x + p.w))]
        pieces = [replace(p, x=x0, w=x1 - x0) for p, x0, x1 in ends if x1 > x0]
    return pieces


def outline_keeps(outlines: Sequence[Outline], room: OutlineRoom | None, page: int, placed: Sequence[Placed] = ()) -> tuple[Keep, ...]:
    """The page's frames as keeps: the four edges as boxes one frame line wide on the line, and the label box (R900, UO6)."""
    keeps: list[Keep] = []
    for o in outlines:
        if o.page != page or room is None:
            continue
        b = o.box
        g, line = around(b, FRAME_HALF), 2 * FRAME_HALF
        ends = (Box(g.x, g.y, g.w, line), Box(g.x, b.y + b.h - FRAME_HALF, g.w, line))
        edges = tuple(piece for e in ends for piece in _uncovered(e, [p.body for p in placed]))
        sides = (Box(g.x, g.y, line, g.h), Box(b.x + b.w - FRAME_HALF, g.y, line, g.h))
        keeps += [Keep("", e, KeepKind.OUTLINE, o.key) for e in (*edges, *sides)]
        keeps.append(Keep("", o.label, KeepKind.OUTLINE, f"title of {o.key}"))
    return tuple(keeps)
