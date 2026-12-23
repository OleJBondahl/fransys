"""The annex stage: boxes printed beside a placed symbol, set after the symbols and wires (R345).

An `Annex` is a box of known size with named spots relative to its owner's placed body.
Annexes with the same `stack` and spot name stack by `grow`, in the order given. The core sorts
nothing and invents no size or spot: the caller measures both.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from typing import TYPE_CHECKING, NamedTuple

from .annex_values import AnnexBox
from .clearance import Keep, KeepKind, room, through_interior
from .errors import CoreError
from .geometry import around, inside, overlaps, union
from .outline import margined
from .outputs import Demand
from .values import Box, Finding

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from .annex_values import Annex, Spot
    from .outputs import Placed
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
    return any(_off(box, b) < _off(box, own) for b in bodies)


class Cand(NamedTuple):
    """One candidate of an annex: its spot's name, its box and whether the box is turned."""

    name: str
    box: Box
    turned: bool


Cands = Sequence[Cand]
KeepSplit = tuple[Sequence[Keep], Sequence[Keep]]


def _solid(box: Box) -> Keep:
    return Keep("", box, KeepKind.TEXT, "")


def _met(box: Box, ink: KeepSplit) -> tuple[Keep, ...]:
    """The keeps `box` meets: a solid it shares interior with, a wire `through_interior` says crosses it, as struck_texts reads it (R4410)."""
    return (*room(_probe(box), ink[0]), *(k for k in ink[1] if through_interior((k.box.x, k.box.y), (k.box.x + k.box.w, k.box.y + k.box.h), box)))


def _free(box: Box, ink: KeepSplit, area: Size | None) -> bool:
    """Whether a label stands at `box`: inside the content box and sharing no interior with a solid and no wire meeting it (LABEL-LADDER)."""
    return (area is None or inside(box, area)) and not _met(box, ink)


def _first(spots: Cands, ink: KeepSplit, on: tuple[Size | None, int]) -> Cand | None:
    """The first free candidate, one with a wire within the gap taken last (R1118); None when every one is blocked."""
    area, gap = on
    free = [s for s in spots if _free(s[1], ink, area)]
    return next((s for s in free if not room(_probe(around(s[1], gap)), ink[1])), free[0] if free else None)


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
        hit = [j for j, a in enumerate(labels) if j not in blocked and j != i and overlaps(a.box, box)]
        if len(hit) > moves or not _free(box, ink, area):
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
    on: tuple[int, Size | None, int],
    prior: Sequence[AnnexBox],
) -> tuple[list[AnnexBox], list[int]]:
    """Each annex at its first free candidate in order; a blocked one stands at its first inside the content box and is listed."""
    (static, wires), (page, area, gap) = ink, on
    labels: list[AnnexBox] = []
    blocked: list[int] = []
    for i, (annex, spots) in enumerate(zip(annexes, cands, strict=True)):
        ordered = _preferred(spots, prior[i] if i < len(prior) else None)
        got = _first(ordered, ([*static, *(_solid(a.box) for j, a in enumerate(labels) if j not in blocked)], wires), (area, gap))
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


def _probe(box: Box) -> Box:
    """The box less its rim: a keep touching its edge does not hit it."""
    return Box(box.x + 1, box.y + 1, box.w - 2, box.h - 2)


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
    ink: KeepSplit = ([k for k in keeps if k.kind != KeepKind.WIRE], [k for k in keeps if k.kind == KeepKind.WIRE])
    cands = _candidates(annexes, placed)
    labels, blocked = _greedy(annexes, cands, ink, on[:3], prior)
    for i in list(blocked):
        roomed = _make_room(i, cands, labels, (ink, blocked), (area, gap, moves))
        if roomed is not None:
            labels = roomed
            blocked.remove(i)
    rung = {i: _rung(cands[i], ink, area, (annexes[i].owner, room), placed) for i in blocked}
    asks = {i: _asks(annexes[i], placed[annexes[i].owner], rung[i]) for i in blocked}
    return labels, [_unplaced(annexes[i], page, asks[i]) for i in blocked], asks


def reseat_labels(
    annexes: Sequence[Annex], placed: Mapping[str, Placed], keeps: Sequence[Keep], on: tuple[Size | None, int], labels: Sequence[AnnexBox]
) -> tuple[AnnexBox, ...]:
    """Each label reading as another's moves to its first spot nearer its own that is free of the wires, marks and other labels.

    None farther from its own body than it stands (R6897). One with no such spot stays (LABEL-LADDER). It moves no wire.
    """
    ink: KeepSplit = ([k for k in keeps if k.kind != KeepKind.WIRE], [k for k in keeps if k.kind == KeepKind.WIRE])
    bodies = [placed[a.owner].body for a in annexes]
    out, cands, moved = list(labels), _candidates(annexes, placed), True
    while moved:  # a move frees room for an earlier label; each label moves once at most, so this ends
        moved = False
        for i, (spots, own) in enumerate(zip(cands, bodies, strict=True)):
            if not _anothers(out[i].box, own, bodies):
                continue
            held = ([*ink[0], *(_solid(a.box) for j, a in enumerate(out) if j != i)], ink[1])
            if got := _first([c for c in spots if _off(c.box, own)[0] <= _off(out[i].box, own)[0] and not _anothers(c.box, own, bodies)], held, on):
                out[i], moved = replace(out[i], box=got.box, spot=got.name, turned=got.turned), True
    return tuple(out)


def text_keeps(labels: Iterable[AnnexBox]) -> tuple[Keep, ...]:
    """Each label as a keep of kind "text" owned by its tag, not its symbol: the symbol's own markers keep clear of it too."""
    return tuple(Keep("", a.box, KeepKind.TEXT, f"{a.owner}:text") for a in labels)
