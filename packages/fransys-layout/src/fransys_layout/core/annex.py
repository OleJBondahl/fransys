"""The annex stage: boxes printed beside a placed symbol, set after the symbols and wires (R345).

An `Annex` is a box of known size with named spots relative to its owner's placed body.
Annexes with the same `stack` and spot name stack by `grow`, in the order given. The core sorts
nothing and invents no size or spot: the caller measures both.
"""

from __future__ import annotations

from collections.abc import Container, Sequence
from dataclasses import replace
from itertools import chain
from typing import TYPE_CHECKING, NamedTuple

from .annex_values import AnnexBox
from .clearance import Keep, KeepKind, room, texts_meet, through_interior
from .errors import CoreError
from .geometry import around, inside, overlaps, union
from .outline import FRAME_HALF, _unshared, foot_spots, margined
from .outputs import Demand
from .values import Box, Finding

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from .annex_values import Annex, Spot
    from .outputs import Outline, Placed
    from .values import OutlineRoom, Size


def _wire_x(placed: Placed, spot: Spot) -> int | None:
    """The x of the wire the box keeps beside: the outermost pin on the spot's body edge."""
    body = placed.body
    edge = body.y + body.h if spot.corner[0] == "B" else body.y
    xs = [p.x for p in placed.pin_xy if p.y == edge]
    return (max(xs) if spot.corner[1] == "R" else min(xs)) if xs else None


def spot_box(placed: Placed, size: Size, spot: Spot, used: int) -> Box:
    """The annex's box at `spot`; `used` is the height the stack holds before it."""
    body = placed.body
    right = spot.corner[1] == "R"
    x = body.x + (body.w if right else 0) + spot.dx
    y = body.y + (body.h if spot.corner[0] == "B" else 0) + spot.dy
    y += used if spot.grow == "down" else -used
    wire = _wire_x(placed, spot) if spot.clear else None
    if wire is not None:
        x = max(x, wire + spot.clear) if right else min(x, wire - spot.clear - size.w)
    return Box(x, y, size.w, size.h)


def _size(annex: Annex, spot: Spot) -> Size:
    """The size of `annex` at `spot`: the measured turned size for a turned spot."""
    if not spot.turned:
        return annex.size
    if annex.turned is None:
        msg = f"annex of {annex.owner} has a turned spot {spot.name} but no turned size: pass Annex.turned from the symdef layer"
        raise CoreError(msg)
    return annex.turned


def _candidates(annexes: Sequence[Annex], owners: Mapping[str, Placed]) -> list[list[Cand]]:
    """(spot, box) per annex in preference order; stacked annexes sit past the heights before."""
    held: dict[tuple[str, str | None, str], int] = {}
    out = []
    for annex in annexes:
        placed = owners[annex.owner]
        spots = annex.spots.get(placed.orient)
        if not spots:
            msg = f"annex of {annex.owner} has no spot at {placed.orient}: pass spots for each turn"
            raise CoreError(msg)
        keys = [(annex.owner, annex.stack, s.name) for s in spots]
        used = [held.get(k, 0) if annex.stack is not None else 0 for k in keys]
        out.append([Cand(s.name, spot_box(placed, _size(annex, s), s, u), s.turned) for s, u in zip(spots, used, strict=True)])
        for k, u in zip(keys, used, strict=True):
            held[k] = u + annex.size.h
    return out


def _off(box: Box, body: Box) -> tuple[int, int]:
    """How far `box` stands off `body`: the squared gap between them, then four times the squared distance of their centres.

    The gap first: a label at the corner of a wide box is far from the box's centre and still reads as its own.
    """
    dx = max(body.x - box.x - box.w, box.x - body.x - body.w, 0)
    dy = max(body.y - box.y - box.h, box.y - body.y - body.h, 0)
    return dx**2 + dy**2, (2 * box.x + box.w - 2 * body.x - body.w) ** 2 + (2 * box.y + box.h - 2 * body.y - body.h) ** 2


def _anothers(box: Box, own: Box, bodies: Sequence[Box]) -> bool:
    """Whether some body in `bodies` stands nearer to `box` than `own` does: the box reads as its label (LABEL-LADDER)."""
    here = _off(box, own)
    return any(_off(box, b) < here for b in bodies)


class Cand(NamedTuple):
    """One candidate of an annex: its spot's name, its box and whether the box is turned."""

    name: str
    box: Box
    turned: bool


_MOVED = (KeepKind.TEXT, KeepKind.OUTLINE, KeepKind.KEEPOUT, KeepKind.BODY)  # what a recut moves off a column rung
Cands = Sequence[Cand]
KeepSplit = tuple[Sequence[Keep], Sequence[Keep]]


def _solid(box: Box) -> Keep:
    return Keep("", box, KeepKind.TEXT, "")


def _met(box: Box, ink: KeepSplit) -> tuple[Keep, ...]:
    """The keeps `box` meets: a solid it shares interior with (a marker's: touches; a text's: `texts_meet`), a wire crossing it (R4410)."""
    solids = (
        k
        for k in room(box, ink[0])
        if k.kind is KeepKind.MARKER or (texts_meet(box, k.box) if k.kind is KeepKind.TEXT else room(around(box, -1), (k,)))
    )
    return (*solids, *(k for k in ink[1] if through_interior((k.box.x, k.box.y), (k.box.x + k.box.w, k.box.y + k.box.h), box)))


def split_ink(keeps: Sequence[Keep]) -> tuple[list[Keep], list[Keep]]:
    """The keeps as the solids and the wires `free` reads."""
    return [k for k in keeps if k.kind != KeepKind.WIRE], [k for k in keeps if k.kind == KeepKind.WIRE]


def free_spot(box: Box, ink: KeepSplit, area: Size | None) -> bool:
    """Whether a label stands at `box`: inside the content box and meeting no solid's interior, no marker's edge and no wire (LABEL-LADDER)."""
    return (area is None or inside(box, area)) and not _met(box, ink)


def _first(spots: Cands, ink: KeepSplit, on: tuple[Size | None, int], own: tuple[Box, Sequence[Box]] | None = None) -> Cand | None:
    """The first free candidate, one with a wire within the gap taken last (R1118); None when every one is blocked.

    A pick reading as another's (`own`) gives way to a spot reading as its owner's, a gap off every wire and text (R7201).
    """
    area, gap = on
    free = (s for s in spots if free_spot(s[1], ink, area))  # tested as asked: a spot past the pick costs nothing
    head = next(free, None)
    pick = head and next((s for s in chain([head], free) if not room(around(s[1], gap - 1), ink[1])), head)
    if pick is None or own is None or not _anothers(pick[1], *own):
        return pick
    body, bodies = own
    most = _off(pick[1], body)[0]
    near = (s for s in spots if _off(s[1], body)[0] <= most and free_spot(s[1], ink, area))  # never farther off than that pick (R6897)
    texts = [*ink[1], *(k for k in ink[0] if k.kind == KeepKind.TEXT)]
    return next((s for s in near if not _anothers(s[1], body, bodies) and not room(around(s[1], gap - 1), texts)), pick)


def _move_out(hit: Sequence[int], box: Box, cands: Sequence[Cands], ink: KeepSplit, on: tuple[Size | None, int]) -> list[tuple[int, AnnexBox]] | None:
    """Each label of `hit` at its first free candidate with `box` taken; None when one has none."""
    solids, wires = ink
    moved = []
    for j in hit:
        found = _first(cands[j], ([*solids, _solid(box), *(_solid(m[1].box) for m in moved)], wires), on)
        if found is None:
            return None
        moved.append((j, AnnexBox("", 0, found.box, found.name, found.turned)))
    return moved


def _make_room(
    i: int,
    cands: Sequence[Cands],
    labels: Sequence[AnnexBox],
    held: tuple[KeepSplit, Sequence[int]],
    on: tuple[Size | None, int, int],
) -> list[AnnexBox] | None:
    """The labels with annex i at a candidate where at most `moves` standing ones are, each moved to another free one: one step, never a search."""
    ink, blocked = held
    area, gap, moves = on
    for name, box, turned in cands[i]:
        hit = [j for j, a in enumerate(labels) if j not in blocked and j != i and texts_meet(a.box, box)]
        if len(hit) > moves or not free_spot(box, ink, area):
            continue
        rest = [*ink[0], *(_solid(a.box) for j, a in enumerate(labels) if j not in blocked and j not in hit)]
        if (moved := _move_out(hit, box, cands, (rest, ink[1]), (area, gap))) is not None:
            out = list(labels)
            for j, to in moved:
                out[j] = replace(labels[j], box=to.box, spot=to.spot, turned=to.turned)
            out[i] = replace(labels[i], box=box, spot=name, turned=turned)
            return out
    return None


def _preferred(spots: Cands, prior: AnnexBox | None) -> list[Cand]:
    """The candidates with the box a label stood at the round before first: a label does not move without cause."""
    return [*(s for s in spots if prior and s[1] == prior.box), *(s for s in spots if not prior or s[1] != prior.box)]


def _marker_held(spots: Cands, ink: KeepSplit, area: Size | None) -> Cand | None:
    """The first candidate in the content box that only markers block: a blocked label stands there, so a marker steps off it (R3829)."""
    for c in spots:
        found = _met(c[1], ink) if area is None or inside(c[1], area) else ()
        if found and all(k.kind == KeepKind.MARKER for k in found):
            return c
    return None


def _greedy(
    annexes: Sequence[Annex],
    cands: Sequence[Cands],
    ink: KeepSplit,
    on: tuple[int, Size | None, int, Sequence[Box]],
    prior: Sequence[AnnexBox],
) -> tuple[list[AnnexBox], list[int]]:
    """Each annex at its first free candidate in order; a blocked one stands at its first inside the content box and is listed."""
    (static, wires), (page, area, gap, bodies) = ink, on
    labels: list[AnnexBox] = []
    blocked: list[int] = []
    for i, (annex, spots) in enumerate(zip(annexes, cands, strict=True)):
        tried = _preferred(spots, prior[i] if i < len(prior) else None)
        got = _first(tried, ([*static, *(_solid(a.box) for j, a in enumerate(labels) if j not in blocked)], wires), (area, gap), (bodies[i], bodies))
        stand = got or _marker_held(spots, ink, area) or next((c for c in spots if area is None or inside(c[1], area)), spots[0])
        labels.append(AnnexBox(annex.owner, page, stand.box, stand.name, stand.turned))
        blocked += [] if got else [i]
    return labels, blocked


def _unplaced(annex: Annex, page: int, ask: Demand) -> Finding:
    text = (
        f"label of {annex.owner} found no room: it needs {ask.box} free beside its owner and no recut gave it; "
        "this is a Fransys defect, report it: no setting changes the layout"
    )
    return Finding("LABEL_NO_ROOM", text, page, annex.owner)


def _asks(annex: Annex, placed: Placed, first: Box) -> Demand:
    """What frees the annex's least-cost rung: that rung's box, relative to the owner's origin, for the owner's footprint to hold (R1831)."""
    return Demand("", 0, owner=annex.owner, box=Box(first.x - placed.x, first.y - placed.y, first.w, first.h))


def _reach(box: Box, room: OutlineRoom | None) -> Box:
    """The box the owner's frame must hold for `box`: `box` with the frame's margin and title room."""
    return (margined(box, room) if room else None) or box


def _frees(box: Box, ink: KeepSplit, owner: str, frame: OutlineRoom | None) -> bool:
    """Whether growing the owner's frame to hold `box` frees it: only frame edges cross it and the grown frame meets no keep but the owner's."""
    reach = _reach(box, frame)
    return all(k.kind == KeepKind.OUTLINE for k in _met(box, ink)) and all(k.kind == KeepKind.OUTLINE or k.owner == owner for k in _met(reach, ink))


def _cost(box: Box, foot: Box, room: OutlineRoom | None) -> int:
    """The area the owner's footprint `foot` takes once it holds `box` and the frame room around it."""
    u = union(foot, _reach(box, room))
    return u.w * u.h


def _rung(spots: Cands, ink: KeepSplit, area: Size | None, framed: tuple[str, OutlineRoom | None], placed: Mapping[str, Placed]) -> Box:
    """The rung a blocked label asks its owner to free: the first inside the content box that growing the owner's frame (`framed`: owner, room) frees.

    A rung another keep blocks stays blocked however the frame grows; a rung whose grown footprint meets a placed neighbour's
    footprint it did not already meet is taken last (R2958); with none freed, the first inside the content box.
    """
    foot = placed[framed[0]].footprint
    held = [c.box for c in spots if area is None or inside(c.box, area)]
    freed = [b for b in held if _frees(b, ink, *framed)]
    near = [p.footprint for p in placed.values() if p.page == placed[framed[0]].page and not overlaps(foot, p.footprint)]
    fits = [b for b in freed if not any(overlaps(union(foot, _reach(b, framed[1])), f) for f in near)]
    return min(fits or freed, key=lambda b: _cost(b, foot, framed[1]), default=None) or next(iter(held), spots[0].box)


def place_labels(
    annexes: Sequence[Annex],
    placed: Mapping[str, Placed],
    keeps: Sequence[Keep],
    on: tuple[int, Size | None, int, int] | tuple[int, Size | None, int, int, OutlineRoom | None],
    prior: Sequence[AnnexBox] = (),
) -> tuple[list[AnnexBox], list[Finding], dict[int, Demand]]:
    """Each annex at its first free candidate; `keeps` is the page's ledger and wires, `on` its page, content box, wire gap, MOVES (R1479), room.

    A label with none free makes room once, by moving the labels in its way; one still blocked stands at its first
    candidate in the content box, holds no room, is a LABEL_NO_ROOM finding; its Demand is the least-cost rung growing the owner's frame frees.
    """
    # KI-1123: a label can still sit on the dashed unit-box edge or between the dashed and the solid box line (TEXT-KEEPS-BOX-EDGE)
    page, area, gap, moves, *rest = on
    room = rest[0] if rest else None
    ink = split_ink(keeps)
    cands = _candidates(annexes, placed)
    labels, blocked = _greedy(annexes, cands, ink, (page, area, gap, [placed[a.owner].body for a in annexes]), prior)
    for i in list(blocked):
        roomed = _make_room(i, cands, labels, (ink, blocked), (area, gap, moves))
        if roomed is not None:
            labels = roomed
            blocked.remove(i)
    rung = {i: _rung(cands[i], ink, area, (annexes[i].owner, room), placed) for i in blocked}
    held = {i: around(b, FRAME_HALF) if any(k.kind == KeepKind.OUTLINE for k in _met(b, ink)) else b for i, b in rung.items()}  # off the frame line
    asks = {i: _asks(annexes[i], placed[annexes[i].owner], held[i]) for i in blocked}
    return labels, [_unplaced(annexes[i], page, asks[i]) for i in blocked], asks


def stood_at(sizes: tuple[Annex, Annex], placed: Placed, at: AnnexBox, keeps: Sequence[Keep], area: Size | None) -> AnnexBox | None:
    """`at`, laid with the first annex of `sizes`, standing at the same rung with the second; None when it meets a keep or leaves the box (R6802).

    A rung is its place in the ladder, not the spot's name: a name repeats along it.
    """
    was, now = (_candidates([a], {a.owner: placed})[0] for a in sizes)
    rung = next(n for n, c in enumerate(was) if (c.name, c.box, c.turned) == (at.spot, at.box, at.turned))
    return replace(at, box=now[rung].box) if free_spot(now[rung].box, split_ink(keeps), area) else None


def _line(box: Box, side: int) -> Box:
    at = (box.y, box.y + box.h, box.x, box.x + box.w)[side] - FRAME_HALF
    return Box(box.x, at, box.w, 2 * FRAME_HALF) if side in (0, 1) else Box(at, box.y, 2 * FRAME_HALF, box.h)


def _along(box: Box, side: int, wires: Sequence[Keep]) -> bool:
    return any(not (k.box.h if side in (0, 1) else k.box.w) and overlaps(_line(box, side), k.box) for k in wires)


def _touches(box: Box, new: Box, side: int, ink: KeepSplit, held: Sequence[Box]) -> bool:
    """Whether a new line of `new` touches a solid or a `held` thing (a member's stub marker may cross)."""
    flat, at = side in (0, 1), (new.y, box.y + box.h, new.x, box.x + box.w)[side]
    passed = Box(new.x, at, new.w, new.h - box.h) if flat else Box(at, new.y, new.w - box.w, new.h)
    lines, solids = (_line(new, side), *(_line(passed, n) for n in ((2, 3) if flat else (0, 1)))), [k for k in ink[0] if k.kind != KeepKind.MARKER]
    return any(room(line, solids) or any(overlaps(line, f) for f in held) for line in lines)


def off_wires(outline: Outline, ink: KeepSplit, foreign: Sequence[Box], on: tuple[Size | None, int, Container[str]]) -> Outline | None:
    """`outline` with each line a wire runs along moved out by wiring steps (`on`: content box, step, members) to a free one; None if none."""
    (area, step, members), box, label = on, outline.box, outline.label
    held = [*foreign, *(k.box for k in ink[0] if k.kind != KeepKind.OUTLINE and k.owner.removesuffix(":text") not in members)]
    while (side := next((n for n in range(4) if n != outline.mating and _along(box, n, ink[1])), None)) is not None:
        by, new, title = 0, box, label
        while new == box or _along(new, side, ink[1]) or (side in (0, 2) and _met(title, (ink[0], ()))) or _touches(box, new, side, ink, held):
            by += step
            up, down, left, right = (by * (n == side) for n in range(4))
            new = Box(box.x - left, box.y - up, box.w + left + right, box.h + up + down)
            title = replace(label, x=label.x - left, y=label.y - up)
            if (area and not inside(new, area, edge="closed")) or any(overlaps(new, f) and not overlaps(box, f) for f in held):
                return None
        box, label = new, title
    return replace(outline, box=box, label=label)


def _outward(box: Box, label: Box, rise: int, *, down: bool) -> tuple[tuple[int, int], Box, Box, Box]:
    """The frame's edge at the title and the title `rise` outward: rank, frame, title, the band the frame takes in."""
    far = replace(box, y=box.y if down else box.y - rise, h=box.h + rise)
    band = Box(box.x, box.y + box.h + FRAME_HALF if down else far.y - FRAME_HALF, box.w, rise)
    return (1, rise), far, replace(label, y=label.y + rise if down else label.y - rise), band


def title_clear(outline: Outline, keeps: Sequence[Keep], foreign: Sequence[Box], on: tuple[Size | None, int, int, Container[str]]) -> Outline:
    """`outline` off the wires (`off_wires`), a title a wire crosses slid right along its top to the first free spot (UNIT-OUTLINE).

    `keeps` is what stands on the page apart from this frame, `on` the content box, the wire gap, the wiring step and the members.
    A frame with no free line stays on its wire. With no spot sideways the edge at the title moves out, the title `gap` past the wires.
    """
    area, gap, step, members = on
    ink = split_ink(keeps)
    clear = off_wires(outline, ink, foreign, (area, step, members))
    base, moving = (clear, ink) if clear else (outline, (ink[0], ()))  # no free line: no line is moved
    box, label = base.box, base.label
    if not any(through_interior((w.box.x, w.box.y), (w.box.x + w.box.w, w.box.y + w.box.h), label) for w in ink[1]):
        return base
    # (rank, frame, title, what the frame's new line takes in): sideways by x with a new right edge, then outward at the title's edge
    wides = [
        ((0, x), replace(box, w=max(box.w, x + label.w + label.x - 2 * box.x)), replace(label, x=x))
        for w in (*ink[1], *(k for k in ink[0] if k.kind == KeepKind.TEXT))
        if (x := w.box.x + w.box.w + gap) > label.x
    ]
    tries = [(rank, wide, moved, Box(wide.x + wide.w - FRAME_HALF, wide.y, 2 * FRAME_HALF, wide.h), ink[0]) for rank, wide, moved in wides]
    down, bare = base.mating == 0, _unshared(ink[0], box)  # a mating top edge never rises: the bottom edge sinks, the title under the wires
    rises = (w.box.y + w.box.h + gap - label.y if down else label.y - w.box.y + gap + label.h for w in ink[1])  # to `gap` past each wire
    tries += [(*_outward(box, label, r, down=down), bare) for r in rises if r > 0]
    tries += [((2, r), *_outward(box, foot, r, down=True)[1:], bare) for foot, r in foot_spots(base, gap, ink[0])]  # no spot at the top
    spots = [
        (rank, got.box, got.label)
        for rank, wide, moved, new, against in tries
        if (wide == box or ((area is None or inside(wide, area)) and not any(overlaps(wide, f) for f in foreign) and not room(new, against)))
        and (got := off_wires(replace(base, box=wide, label=moved), moving, foreign, (area, step, members)))
        and free_spot(
            got.label if rank[0] else replace(got.label, x=got.label.x - gap + 1, w=got.label.w + gap - 1), ink, area
        )  # sideways: gap on its left
        and not (rank[0] and _met(replace(got.label, y=got.label.y - gap, h=got.label.h + 2 * gap), ((), ink[1])))  # outward: gap over and under
    ]
    _, wide, moved = min(spots, default=((0, 0), box, label))
    return replace(base, box=wide, label=moved)


def reseat_labels(
    annexes: Sequence[Annex],
    placed: Mapping[str, Placed],
    keeps: Sequence[Keep],
    on: tuple[Size | None, int, Container[str]],
    labels: Sequence[AnnexBox],
) -> tuple[AnnexBox, ...]:
    """Each label reading as another's moves to its first free spot nearer its own and no farther off it (R6897).

    A free spot meets no wire, mark or other label; with none it stays, as a run's strip tag in `on[2]` does (LABEL-LADDER). No wire moves.
    """
    ink = split_ink(keeps)
    bodies = [placed[a.owner].body for a in annexes]
    out, cands, moved = list(labels), _candidates(annexes, placed), True
    while moved:  # a move frees room for an earlier label; each label moves once at most, so this ends
        moved = False
        for i, (spots, own) in enumerate(zip(cands, bodies, strict=True)):
            if annexes[i].owner in on[2] or not _anothers(out[i].box, own, bodies):
                continue
            held = ([*ink[0], *(_solid(a.box) for j, a in enumerate(out) if j != i)], ink[1])
            gap = _off(out[i].box, own)[0]
            if got := _first([c for c in spots if _off(c.box, own)[0] <= gap and not _anothers(c.box, own, bodies)], held, on[:2]):
                out[i], moved = replace(out[i], box=got.box, spot=got.name, turned=got.turned), True
    return tuple(out)


def crowded(
    annexes: Sequence[Annex],
    placed: Mapping[str, Placed],
    keeps: Sequence[Keep],
    on: tuple[Size | None, int, Container[str], Mapping[tuple[str, bool], Demand]],
    labels: Sequence[AnnexBox],
) -> list[Demand]:
    """The room for each label reading as another's (its column rung, unmarked, in the page), or past its frame by a name end to end."""
    after = reseat_labels(annexes, placed, keeps, on[:3], labels)
    bodies, rims = [placed[a.owner].body for a in annexes], [k for k in keeps if k.kind == KeepKind.OUTLINE]
    ink, area, seen = split_ink(keeps), on[0], [_solid(o.box) for o in after]
    out: list[Demand] = []
    for annex, at, spots, own in zip(annexes, after, _candidates(annexes, placed), bodies, strict=True):
        shut = [c for c in spots if _met(c.box, (seen, ())) and not (room(c.box, seen, "open") or _met(c.box, ink) or room(union(own, c.box), rims))]
        out += [d for k, d in on[3].items() if shut and k == (annex.owner, shut[0].box.x < own.x) and room(union(own, at.box), rims)]
        if annex.owner in on[2] or not _anothers(at.box, own, bodies):
            continue
        for cand, spot in zip(spots, annex.spots[placed[annex.owner].orient], strict=True):
            fits = spot.column and (area is None or inside(replace(cand.box, x=1, y=1), area))
            if fits and all(k.kind in _MOVED for k in _met(cand.box, ink)) and not _anothers(cand.box, own, bodies):
                out.append(_asks(annex, placed[annex.owner], cand.box))
                break
    return out


def text_keeps(labels: Iterable[AnnexBox]) -> tuple[Keep, ...]:
    """Each label as a keep of kind "text" owned by its tag, not its symbol: the symbol's own markers keep clear of it too."""
    return tuple(Keep("", a.box, KeepKind.TEXT, f"{a.owner}:text") for a in labels)
