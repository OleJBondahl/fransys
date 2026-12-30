"""A cable's name along its drawn wires, once at each device needed to reach every core (CABLE-NAME-ON-WIRES, R6811)."""

from __future__ import annotations

from collections import Counter
from dataclasses import replace
from itertools import pairwise
from typing import TYPE_CHECKING, NamedTuple, cast

from .anchors import wire_keeps
from .annex import free_spot, split_ink
from .annex_values import Annex, Spot
from .clearance import Keep, KeepKind
from .cut_pieces import joined, key, through
from .geometry import overlaps
from .junctions import page_junctions
from .outputs import Demand
from .route_env import pin_point, pin_side
from .route_labels import page_labels
from .route_tree import on_segment
from .row_extent import grid_up
from .sides import SIDE_STEP
from .values import Box, Finding, Size

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping, Sequence

    from .annex_values import AnnexBox, CableCore
    from .flow_values import CrossLink
    from .outputs import Placed, Wire
    from .route_env import RouteEnv
    from .route_runs import Runs
    from .values import XY, PinRef

type Segment = tuple[XY, XY]
type PageLabels = tuple[tuple[AnnexBox, ...], tuple[Keep, ...], tuple[Finding, ...], tuple[Demand, ...]]
type Candidate = tuple[bool, int, Box, bool]  # near another net's wire, offset from the pin, box, turned


class _Laid(NamedTuple):
    """What stands on a page as its cable names are placed."""

    wires: Sequence[Wire]
    segments: Collection[Segment]
    ink: tuple[list[Keep], list[Keep]]


class Names(NamedTuple):
    """The cable names one page asks for.

    `stood` gives each annex key its cable and owner, as a strip run does; `short` the name with no wire long enough:
    its room demand and its finding. A key is "cable ID at SYM": a finding prints it with both ids named.
    """

    annexes: tuple[Annex, ...]
    stood: Runs
    short: tuple[tuple[Demand, Finding], ...]


def _run(segments: Collection[Segment], at: XY, way: XY) -> int:
    """How far a wire goes straight from `at` in direction `way`, across joints; 0 with no wire there."""
    end, seen = at, True
    while seen:
        seen = False
        for a, b in segments:
            for p, q in ((a, b), (b, a)):
                if p == end and ((q[0] > p[0]) - (q[0] < p[0]), (q[1] > p[1]) - (q[1] < p[1])) == way:
                    end, seen = q, True
    return abs(end[0] - at[0]) + abs(end[1] - at[1])


def _at(env: RouteEnv, pin: PinRef) -> XY:
    """Where `pin` stands: `_drawn` has taken only cores whose pins are placed."""
    return cast("XY", pin_point(env, pin.sym, pin.pin))


def _way(env: RouteEnv, pin: PinRef) -> XY:
    return SIDE_STEP[pin_side(env, pin.sym, pin.pin)]


def _first_off(env: RouteEnv, pin: PinRef) -> int:
    """How far along its run the first box of a name starts, `label_gap` from the pin's body: every spot and the room asked."""
    at, way, body = _at(env, pin), _way(env, pin), env.placed[pin.sym].body
    # how far the pin already stands out from its body, towards the wire
    out = max(body.x - at[0], at[0] - body.x - body.w) if way[0] else max(body.y - at[1], at[1] - body.y - body.h)
    return max(0, env.options.label_gap - out)


def _box(at: XY, way: XY, size: Size, off: int, beside: int) -> Box:
    """The name's box `off` from `at` along `way`: turned beside a vertical wire, level beside a horizontal one.

    `beside` is its distance from the wire, negative for the left or upper side.
    """
    if way[0] == 0:
        w, h = size.h, size.w
        return Box(at[0] + beside - (w if beside < 0 else 0), at[1] - off - h if way[1] < 0 else at[1] + off, w, h)
    w, h = size.w, size.h
    return Box(at[0] - off - w if way[0] < 0 else at[0] + off, at[1] + beside - (h if beside < 0 else 0), w, h)


def _spots(env: RouteEnv, pin: PinRef, size: Size, segments: Collection[Segment], foreign: Collection[Segment]) -> list[Candidate]:
    """Each box along the pin's straight run; with none there, along the next stretch of the same wire past its first bend.

    The first box starts `label_gap` from the pin's body.
    """
    at, way = _at(env, pin), _way(env, pin)
    step, gap = env.options.wiring_grid, env.options.label_gap
    run = _run(segments, at, way)
    end = (at[0] + way[0] * run, at[1] + way[1] * run)
    past = [(end, turn, _run(segments, end, turn), gap) for turn in ((way[1], way[0]), (-way[1], -way[0]))]
    for stretch in ([(at, way, run, _first_off(env, pin))], past):
        found = []
        for start, along, room, first in stretch:
            for off in range(first, room - size.w + 1, step):
                for beside in (-gap, gap):
                    one = _box(start, along, size, off, beside)
                    wide = Box(one.x - gap, one.y - gap, one.w + 2 * gap, one.h + 2 * gap)
                    near = any(overlaps(wide, _around(a, b)) for a, b in foreign)
                    found.append((near, off, one, along[0] == 0))
        if found:
            return found
    return []


def _around(a: XY, b: XY) -> Box:
    return Box(min(a[0], b[0]), min(a[1], b[1]), abs(b[0] - a[0]) or 1, abs(b[1] - a[1]) or 1)


def _pruned(edges: Collection[Segment], keep: Collection[XY]) -> set[Segment]:
    """`edges` less every dead end but those at `keep`."""
    left = set(edges)
    while True:
        degree = Counter(p for e in left for p in e)
        dead = {e for e in left if any(degree[p] == 1 and p not in keep for p in e)}
        if not dead:
            return left
        left -= dead


def _path(env: RouteEnv, core: CableCore, wires: Sequence[Wire]) -> set[Segment]:
    """The pieces of `wires` on the drawn path between `core`'s two ends, cut at every point of its net (R7508).

    Parted on this page and joined on another, each end keeps its way off the page.
    """
    net = env.net_of.get(core.a, "")
    pins = [(p.sym, at) for p in env.net_pins.get(net, ()) if (at := pin_point(env, p.sym, p.pin))]
    cut = {(min(a, b), max(a, b)) for w in wires if w.net == net for a, b in pairwise(w.points) if a != b}
    for point in {at for _, at in pins} | {at for s in cut for at in s}:
        for a, b in [s for s in cut if point not in s and on_segment(point, *s)]:
            cut = cut - {(a, b)} | {(a, point), (point, b)}
    hub: dict[str, XY] = {}
    # a symbol carries the path from one of its pins to another
    edges = cut | {(min(h, at), max(h, at)) for sym, at in pins if (h := hub.setdefault(sym, at)) != at}
    ends = {at for sym, at in pins if sym in (core.a.sym, core.b.sym)}
    found = _pruned(edges, ends) & cut
    if not found:
        degree = Counter(p for e in edges for p in e)
        off = {p for p, n in degree.items() if n == 1} - {at for _, at in pins}
        found = _pruned(edges, ends | off) & cut
    return found


def _landed(env: RouteEnv, pin: PinRef, segments: Collection[Segment]) -> PinRef:
    """`pin`, or with no wire there its terminal's other pin on the net that a wire leaves: a turned terminal (R7503)."""
    pins = (pin, *(p for p in env.net_pins.get(env.net_of.get(pin, ""), ()) if p.sym == pin.sym and p != pin))
    return next((p for p in pins if pin_point(env, p.sym, p.pin) and _run(segments, _at(env, p), _way(env, p))), pin)


def _drawn(env: RouteEnv, wires: Sequence[Wire], links: Sequence[CrossLink]) -> dict[str, list[tuple[CableCore, Size, set[Segment]]]]:
    """Per cable, the cores whose two pins the laid wires, the page's links and a cell's through pins join, not what the cut planned.

    Each core has its path, and each end is at the pin that path leaves.
    """
    pieces = [(p[0], q) for p in page_junctions(env, wires)[1] for q in p[1:]]
    pieces += [(ln.ends[0].pin, a.pin) for ln in links for a in ln.ends[1:]]
    ink = joined((*pieces, *(p for col in env.columns for lane in col.lanes for p in through(lane.cells, env.net_of))))
    found: dict[str, list[tuple[CableCore, Size, set[Segment]]]] = {}
    for c, size in env.cores:
        if pin_point(env, c.a.sym, c.a.pin) and pin_point(env, c.b.sym, c.b.pin) and ink.find(key(c.a)) == ink.find(key(c.b)):
            path = _path(env, c, (*wires, *env.anchor_leads))
            landed = replace(c, a=_landed(env, c.a, path), b=_landed(env, c.b, path))
            found.setdefault(c.cable, []).append((landed, size, path))
    return found


def _devices(env: RouteEnv, cores: Sequence[CableCore], spots: Mapping[PinRef, Sequence[Candidate]]) -> list[list[PinRef]]:
    """The fewest devices such that every core ends at one of them, each with its pins.

    Most cores first; among equals a device where the name has a free spot, then the most cores on one symbol.
    """
    left = list(cores)
    chosen: list[list[PinRef]] = []
    while left:
        held: dict[str, list[tuple[CableCore, PinRef]]] = {}
        for c in left:
            for device, end in ((c.a_device, c.a), (c.b_device, c.b)):
                held.setdefault(device, []).append((c, end))
        top = sorted(held.values(), key=lambda ends: _at(env, ends[0][1])[::-1])
        best = max(top, key=lambda ends: _score(ends, has_spot=any(spots[e] for _, e in ends)))
        chosen.append(_pins(env, best))
        done = {id(c) for c, _ in best}
        left = [c for c in left if id(c) not in done]
    return chosen


def _pins(env: RouteEnv, ends: Sequence[tuple[CableCore, PinRef]]) -> list[PinRef]:
    return sorted({e for _, e in ends}, key=lambda e: _at(env, e))


def _score(ends: Sequence[tuple[CableCore, PinRef]], *, has_spot: bool) -> tuple[int, bool, int]:
    # how many cores a device holds, whether its name has a spot, then how many cores on one symbol
    return (len({id(c) for c, _ in ends}), has_spot, max(Counter(e.sym for _, e in ends).values()))


def _short(env: RouteEnv, cable: str, said: str, end: PinRef, size: Size) -> tuple[Demand, Finding]:
    """A name with no free spot: the room of the first box beside `end`'s run, and its LABEL_NO_ROOM."""
    sym = end.sym
    placed = env.placed[sym]
    way, off = _way(env, end), _first_off(env, end)
    first = _box(_at(env, end), way, size, off, -env.options.label_gap)
    ask = Box(first.x - placed.x, first.y - placed.y, first.w, first.h)
    text = (
        f"label of {said} found no room: it needs {ask} free beside its wires at {sym} and no recut gave it; "
        "this is a Fransys defect, report it: no setting changes the layout"
    )
    # a name beside a vertical wire is granted to the trunk's drop on the pin's side too, in grid steps
    side, drop = ("N" if way[1] < 0 else "S", grid_up(off + size.w, env.options.wiring_grid)) if way[0] == 0 else ("N", 0)
    return Demand("", 0, owner=sym, box=ask, side=side, drop=drop), Finding("LABEL_NO_ROOM", text, env.page, cable)


def _annex(k: str, placed: Placed, found: Sequence[Candidate], size: Size) -> Annex:
    """The cable's annex at `placed`: each box found, as a spot from the body's top left corner."""
    body = placed.body
    spots = tuple(Spot("TL", "TL", b.x - body.x, b.y - body.y, "down", 0, turned=turned) for _, _, b, turned in found)
    return Annex(k, size, None, {placed.orient: spots}, Size(size.h, size.w))


def named_labels(env: RouteEnv, wires: Sequence[Wire], links: Sequence[CrossLink], labelled: PageLabels) -> tuple[RouteEnv, PageLabels]:
    """`env` and `labelled` with the page's cable names round `wires`, their LABEL_NO_ROOM findings and demands."""
    names = cable_names(env, wires, links)
    if names.annexes:  # a page with no name keeps the labels the wires were routed round
        env = replace(env, annexes=(*env.annexes, *names.annexes), runs=frozendict({**env.runs, **names.stood}))
        labelled = page_labels(env, wires)
    labels, standing, unplaced, needs = labelled
    unplaced = (*unplaced, *(f for _, f in names.short))
    return env, (labels, standing, unplaced, (*needs, *(d for d, _ in names.short)))


def _cable_spots(env: RouteEnv, cores: Sequence[CableCore], size: Size, page: _Laid) -> tuple[dict[PinRef, list[Candidate]], set[PinRef]]:
    """Each core pin's free spots, and the pins a wire leaves."""
    own = {env.net_of.get(p) for c in cores for p in (c.a, c.b)}
    foreign = [s for w in page.wires if w.net not in own for s in pairwise(w.points)]
    # a pin with no wire has no run for a name to stand along
    wired = {e for c in cores for e in (c.a, c.b) if _run(page.segments, _at(env, e), _way(env, e))}
    spots: dict[PinRef, list[Candidate]] = {e: [] for c in cores for e in (c.a, c.b)}
    for e in wired:
        spots[e] = [s for s in _spots(env, e, size, page.segments, foreign) if free_spot(s[2], page.ink, env.area)]
    return spots, wired


def _ink(env: RouteEnv, wires: Sequence[Wire]) -> tuple[list[Keep], list[Keep]]:
    """What a cable name keeps off: the ledger, the wires, and the junction dots, each dot as far off as a wire."""
    gap = env.options.label_gap
    dots = [Keep("", Box(d.x - gap, d.y - gap, 2 * gap, 2 * gap), KeepKind.DOT, d.net) for d in page_junctions(env, wires)[0]]
    return split_ink((*env.ledger, *wire_keeps([*wires, *env.anchor_leads]), *dots))


def cable_names(env: RouteEnv, wires: Sequence[Wire], links: Sequence[CrossLink]) -> Names:
    """One annex per cable and device on the page, over the cores drawn as wires; its candidates are every such core's run."""
    ink = _ink(env, wires)
    annexes, stood, short = [], {}, []
    for cable, drawn in sorted(_drawn(env, wires, links).items()):
        cores, size = [c for c, _, _ in drawn], drawn[0][1]
        paths = {s for _, _, path in drawn for s in path}  # a name stands beside its own cores' wire only
        spots, wired = _cable_spots(env, cores, size, _Laid(wires, paths, ink))
        for ends in _devices(env, cores, spots):
            found = sorted((s for e in ends for s in spots[e]), key=lambda o: o[:2])
            found = [o for o in found if not o[0]] or found
            k = f"cable {cable} at {ends[0].sym}"
            if not found:
                short.append(_short(env, cable, k, next((e for e in ends if e in wired), ends[0]), size))
                continue
            annexes.append(_annex(k, env.placed[ends[0].sym], found, size))
            ink[0].append(Keep("", found[0][2], KeepKind.TEXT, k))  # the next cable's name takes another spot
            stood[k] = (cable, env.placed[ends[0].sym])
    return Names(tuple(annexes), stood, tuple(short))
