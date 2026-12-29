"""A padded bounding box around boxes, and the unit frames built on it: hulls, room findings, keeps (layout-0300, R900)."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from .clearance import Keep, KeepKind
from .errors import CoreError
from .geometry import around, inside, overlaps, row_of
from .outputs import Outline
from .row_extent import grid_out
from .values import Box, Finding

if TYPE_CHECKING:
    from collections.abc import Sequence

    from .outputs import Placements
    from .sym_values import Turned
    from .values import Options, OutlineRoom, PlacementProblem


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


def _framed(content: Sequence[Box], room: OutlineRoom, key: str) -> Box:
    """The hull of the members' rooms (`framed` gave each its margin and label room), widened to its title's label box and the least size (R900)."""
    hull = outline_hull(content, 0)
    label = room.label_of(key)
    return Box(hull.x, hull.y, max(hull.w, label.x + label.w, room.least.w), max(hull.h, room.least.h))


def margined(box: Box | None, room: OutlineRoom) -> Box | None:
    """`box` with the margin on every side and the label room above, as drawn."""
    top = room.label.y + room.label.h
    return box and Box(box.x - room.margin, box.y - top, box.w + 2 * room.margin, box.h + top + room.margin)


def grown(box: Box | None, room: OutlineRoom, step: int) -> Box | None:
    """`margined` grown outward to whole `step` cells (ROW-ON-GRID, R5646): a footprint is whole cells."""
    held = margined(box, room)
    return held and grid_out(held, step)


def _alone(shown: Turned, room: OutlineRoom, keys: Sequence[str], step: int) -> Turned:
    """`shown` with each footprint as wide and high as a frame around it alone, for each frame of `keys`."""
    boxes = [shown.footprint, shown.row_footprint]
    for key in keys:
        boxes = [box and grid_out(_framed((box,), room, key), step) for box in boxes]
    return replace(shown, footprint=boxes[0], row_footprint=boxes[1])


def widened(problem: PlacementProblem, keys: frozenset[str | None], options: Options) -> PlacementProblem:
    """`problem` with each member of the frames `keys` as wide and high as a frame around it alone; itself when none grows."""
    if (room := options.outline) is None:
        return problem
    step = options.wiring_grid
    held: dict[str, list[str]] = {}
    for key, members in problem.hints.frames:
        for member in members if key in keys else ():
            held.setdefault(member, []).append(key)

    symbols = tuple(
        replace(s, views={o: _alone(v, room, held[s.id], step) for o, v in s.views.items()}) if s.id in held else s for s in problem.symbols
    )
    return problem if symbols == problem.symbols else replace(problem, symbols=symbols)


def framed(problem: PlacementProblem, options: Options) -> PlacementProblem:
    """`problem` whose frame members hold the room their frame needs: the margin on every side and the label room above (R1269).

    A footprint is a keep-out, so the pack, the y solve and the cut stand every other box off the frame by construction.
    """
    room = options.outline
    if room is None:
        return problem
    step = options.wiring_grid
    members = frozenset().union(*(m for _, m in problem.hints.frames))
    fits = {
        s.id: {o: replace(v, footprint=grown(v.footprint, room, step), row_footprint=grown(v.row_footprint, room, step)) for o, v in s.views.items()}
        for s in problem.symbols
        if s.id in members
    }
    return replace(problem, symbols=tuple(replace(s, views=fits[s.id]) if s.id in fits else s for s in problem.symbols))


def _runs(members: Sequence[Box], foreign: Sequence[Box]) -> list[list[Box]]:
    """The members of one row band in x order, each joining the first run whose hull with it holds no non-member (R1106).

    The first such run, not the last: at an x tie the last run can be another row's, and a member that fits an earlier run would frame twice.
    """
    runs: list[list[Box]] = []
    for box in sorted(members, key=lambda b: (b.x, b.y)):
        fit = next((r for r in runs if not any(overlaps(outline_hull([*r, box], 0), f) for f in foreign)), None)
        if fit is None:
            runs.append([box])
        else:
            fit.append(box)
    return runs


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
            foreign = [p.footprint for p in page.placed if p.sym not in members]
            mine = [(row_of(page.bands, p.body.y + p.body.h // 2), p.footprint) for p in page.placed if p.sym in members]
            runs = [r for band in range(-1, len(page.bands)) for r in _runs([f for b, f in mine if b == band], foreign)]
            for run, boxes in enumerate(runs):
                box = _framed(boxes, room, unit)
                if inside(box, problem.area, edge="closed") and not any(overlaps(box, f) for f in foreign):
                    lab = room.label_of(unit)
                    out.append(Outline(unit, page.page, box, run, Box(box.x + lab.x, box.y + lab.y, lab.w, lab.h)))
                else:
                    found.append(Finding("OUTLINE_NO_ROOM", f"unit {unit}: no room for its frame", page.page, unit))
    return tuple(out), tuple(found)


def outline_keeps(outlines: Sequence[Outline], room: OutlineRoom | None, page: int) -> tuple[Keep, ...]:
    """The page's frames as keeps: the four edges as boxes one frame line wide on the line, and the label box (R900, UO6)."""
    keeps: list[Keep] = []
    for o in outlines:
        if o.page != page or room is None:
            continue
        b = o.box
        g, line = around(b, FRAME_HALF), 2 * FRAME_HALF
        edges = (Box(g.x, g.y, g.w, line), Box(g.x, b.y + b.h - FRAME_HALF, g.w, line))
        sides = (Box(g.x, g.y, line, g.h), Box(b.x + b.w - FRAME_HALF, g.y, line, g.h))
        keeps += [Keep("", e, KeepKind.OUTLINE, o.key) for e in (*edges, *sides)]
        keeps.append(Keep("", o.label, KeepKind.OUTLINE, f"title of {o.key}"))
    return tuple(keeps)
