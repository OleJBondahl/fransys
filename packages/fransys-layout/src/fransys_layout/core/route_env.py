"""Stage 6 environment: what one page's wires read, built once per page from stages 1 to 5.

`Drawn` is what a wire-making function returns; nothing here draws.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from itertools import pairwise
from typing import TYPE_CHECKING

from .anchors import HELD, Stood, page_keeps
from .arrow_reserve import arrow_rows, arrow_sides, leg_fit, leg_rows
from .clearance import Keep, KeepKind, Own, fan_own, pin_points, room
from .cut_drawn import cut_splits, cut_stands, join_pairs, pin_nets
from .cut_pieces import joined, through
from .errors import CoreError
from .leg_lines import leg_feet, leg_lines
from .net_keys import net_of_key, port_key
from .outputs import Marker, Refused, Wire
from .route_astar import anchor
from .values import Box, Finding, PinRef

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

    from fransys_model.kernel import UnionFind

    from .annex_values import Annex, AnnexBox, CableCore
    from .flow_values import Column, CrossLink, CutResult, Fan
    from .outputs import Gap, PagePlacement, Placed, Placements, Trunk
    from .values import XY, Leg, Options, Orientation, PlacementProblem, Side, Size, WireKind


@dataclass(frozen=True, slots=True)
class Jog:
    """A pin-to-pin wire whose ends differ in x: top end, bottom end, and its net.

    `source_top` says which end is the source E6 orders by: the top pin of a jog, the joined
    lane's pin of a join.
    """

    net: str
    top: XY
    bottom: XY
    drawn_as: WireKind = "straight"
    source_top: bool = True
    ends: tuple[PinRef, ...] = ()
    from_foot: bool = False  # nests on the rows next above the lower pin (a box pin's wire, SHORTS-ROUTE)

    @property
    def source_x(self) -> int:
        return (self.top if self.source_top else self.bottom)[0]

    @property
    def dest_x(self) -> int:
        return (self.bottom if self.source_top else self.top)[0]


@dataclass(frozen=True, slots=True)
class Rise:
    """A drop or riser whose straight vertical passes a foreign body: A* routes it to `target`."""

    net: str
    pin: PinRef
    start: XY
    target: XY
    drawn_as: WireKind


@dataclass(frozen=True, slots=True)
class Drawn:
    """Wires, jogs still to be nested, the findings of what could not be drawn, and the rises."""

    wires: tuple[Wire, ...] = ()
    jogs: tuple[Jog, ...] = ()
    findings: tuple[Finding, ...] = ()
    rises: tuple[Rise, ...] = ()
    lost: tuple[Refused, ...] = ()

    def __add__(self, other: Drawn) -> Drawn:
        return Drawn(
            self.wires + other.wires,
            self.jogs + other.jogs,
            self.findings + other.findings,
            self.rises + other.rises,
            self.lost + other.lost,
        )


@dataclass(frozen=True, slots=True)
class RouteEnv:
    """Everything stage 6 reads for one page, so no function takes more than five parameters."""

    page: int
    placed: Mapping[str, Placed]
    columns: tuple[Column, ...]
    net_of: Mapping[PinRef, str]
    net_pins: Mapping[str, tuple[PinRef, ...]]
    fans: Mapping[str, Fan]
    gaps: tuple[Gap, ...]
    trunks: tuple[Trunk, ...]
    bands: tuple[tuple[int, int], ...]
    cross_links: tuple[CrossLink, ...]
    referenced: frozenset[str]
    options: Options
    obstacles: tuple[Keep, ...] = ()
    sides: Mapping[tuple[str, str, Orientation], Side] = frozendict()
    # layout-0334: the content box; the router searches no cell past it (None: no bound)
    area: Size | None = None
    leads: frozenset[PinRef] = frozenset()
    # R472, layout-0390: the foreign port ends no wire passes, built once: a sentinel net per
    # box pin of no net, to its pin point and the cell its stem steps out to
    blocked_ends: Mapping[str, tuple[XY, ...]] = frozendict()
    # (net, upper pin, lower pin) of each connection a fan deals between two cells of a lane: the trunk draws it (R1519)
    dealt: frozenset[tuple[str, PinRef, PinRef]] = frozenset()
    # the one-sided pins that stand a leg, each with the row of the trunk end the leg hangs from (ONE-SIDED-PIN)
    legs: Mapping[PinRef, int] = frozendict()
    # each leg's line from the cut x to its marker's foot, by (fan, row, pole): the one line the marker stage stands at too
    leg_lines: Mapping[tuple[str, int, PinRef], tuple[XY, XY, XY]] = frozendict()
    # the symbol pairs of lane cells joined by a cross-link, not a lane wire (layout-0482)
    joined: frozenset[frozenset[str]] = frozenset()
    # the conductors the loop withholds: each lost link, jog or rise by `lost_key` (REFERENCE-PAIR)
    lost: frozenset[LostKey] = frozenset()
    # the page's reference markers once they stand: a lead runs to the near edge of each one that stands out on its pin's line (MARKER-FREE-SIDE)
    markers: tuple[Marker, ...] = ()
    # the annexes of the symbols on this page, in the problem's order, and the labels the round before stood (LABEL-LADDER)
    annexes: tuple[Annex, ...] = ()
    labels: tuple[AnnexBox, ...] = ()
    # the runs of a strip on this page, whose tags are among the annexes (STRIP-TAG-ONCE)
    runs: Mapping[str, tuple[str, Placed]] = frozendict()
    # the anchors' leads on this page, pin to port: wire ink for the label stage only
    anchor_leads: tuple[Wire, ...] = ()
    # every box a label keeps off, a wire's apart: the obstacles with the page's bodies, slot ink and frames (TP1, `anchors.page_keeps`)
    ledger: tuple[Keep, ...] = ()
    # the cut's drawn conductors: a link's wire joins only ends they join (layout-0634)
    ink: frozenset[tuple[PinRef, PinRef]] = frozenset()
    cores: tuple[tuple[CableCore, Size], ...] = ()
    # the (left, right) poles whose lane still ends at a cut end of each trunk, once the loss withdrew its arrows (R3982)
    standing: Mapping[tuple[int, str, int], tuple[frozenset[int], frozenset[int]]] = frozendict()
    # JOINTS: the pins every conductor of which a stub at the pin carries: the trunk taps none of them
    carried: frozenset[PinRef] = frozenset()
    # the mixed pins with no free side off every fan: each one's leg per orientation, `cut_splits` (REF-AT-SPLIT)
    splits: Mapping[PinRef, Mapping[Orientation, Leg]] = frozendict()


type LostKey = tuple[str, frozenset[PinRef]]


class Unlaid(tuple[str, frozenset[PinRef]]):
    """The key of a withdrawn conductor: no wire is laid for it, and it takes no pin's drop."""

    __slots__ = ()


def lost_key(net: str, ends: Sequence[PinRef]) -> LostKey:
    """The one key of a lost conductor: its net and all its pins, in no order."""
    return net, frozenset(ends)


def ink_parts(env: RouteEnv) -> UnionFind[str]:
    """The pins one drawn conductor holds: the cut's ink pairs, a cell's through pins and a join wire's pins, transitively (layout-0634)."""
    cells = (p for col in env.columns for lane in col.lanes for p in through(lane.cells, env.net_of))
    return joined((*env.ink, *cells, *join_pairs(env.columns)))


def wire_box(p: Placed) -> Box:
    """The box a wire keeps out of: room granted to a label closes no way (ROUTING)."""
    return p.bare or p.footprint


def pin_point(env: RouteEnv, sym: str, pin: str) -> XY | None:
    """The one lookup of a placed pin; None when the symbol or the pin is not on this page."""
    placed = env.placed.get(sym)
    if placed is None:
        return None
    return next(((q.x, q.y) for q in placed.pin_xy if q.pin == pin), None)


def pin_side(env: RouteEnv, sym: str, pin: str) -> Side:
    """The one lookup of the side a placed pin faces; a pin `env.sides` lacks raises CoreError."""
    key = (sym, pin, env.placed[sym].orient)
    if key not in env.sides:
        msg = f"the placed pin {sym}.{pin} turned {key[2]} has no side in the symdef layer's table; measure every orientation of every placed pin"
        raise CoreError(msg)
    return env.sides[key]


def _tap_lead(env: RouteEnv, sym: str, at: XY) -> XY | None:
    """The port of the pin's own anchored lead when it is longer than a step, so a tap lies on it (STAND-TAP)."""
    for w in env.anchor_leads:
        if w.net == sym and w.points[0] == at and max(abs(a - b) for a, b in zip(w.points[-1], at, strict=True)) > env.options.wiring_grid:
            return w.points[-1]
    return None


def is_tapped(env: RouteEnv, sym: str, at: XY) -> bool:
    """Whether the pin at `at` leaves by a tap on its own lead."""
    return _tap_lead(env, sym, at) is not None


def pin_exit(env: RouteEnv, sym: str, pin: str, at: XY) -> tuple[XY, ...]:
    """The one exit of a placed pin: its run out of the footprint to the grid point A* starts at, by its tap where it has one."""
    return anchor(at, wire_box(env.placed[sym]), env.options.wiring_grid, pin_side(env, sym, pin), _tap_lead(env, sym, at))


def body_keeps(placed: Iterable[Placed]) -> tuple[Keep, ...]:
    """A keep for each placed body, never its soft tag room: the one build the router and the marker stand read (R2282)."""
    return tuple(Keep("", p.body, KeepKind.BODY, p.sym) for p in placed)


def hard_keeps(env: RouteEnv) -> tuple[Keep, ...]:
    """The one keep set a wire must not run through: each placed body and the page obstacles (layout-0495)."""
    return body_keeps(env.placed.values()) + tuple(env.obstacles)


def body_hit(env: RouteEnv, net: str, points: Sequence[XY]) -> Keep | None:
    """The first body a run of the wire `points` of `net` passes, through or along its outline, its own pins' bodies too (R1164, layout-0541)."""
    keeps, pins = tuple(k for k in hard_keeps(env) if k.kind == KeepKind.BODY), pin_points(env.placed)
    own, ends = own_syms(env, net_of_key(net), net), (points[0], points[-1])
    runs = (Box(min(ax, bx), min(ay, by), abs(bx - ax), abs(by - ay)) for (ax, ay), (bx, by) in pairwise(points))
    return next((k for run in runs for k in room(run, keeps, own=Own(own, wire=(ends, pins)))), None)


def own_syms(env: RouteEnv, net: str, fan: str | None = None) -> frozenset[str]:
    """The symbols a wire belongs to: the net's pins and those of its fan (R515, R-A)."""
    own = frozenset(r.sym for r in env.net_pins.get(net, ()))
    home = env.fans.get(fan) or next((f for f in env.fans.values() if f.bundled and fan in f.nets), None)
    return own | fan_own(home) if home is not None else own


def _page_columns(cut: CutResult, page: int) -> tuple[Column, ...]:
    plan = next(p for p in cut.spec.pages if p.page == page)
    named = {c for row in plan.rows for c in row.columns}
    return tuple(c for c in cut.flow.columns if c.id in named)


def pin_sides(problem: PlacementProblem) -> frozendict[tuple[str, str, Orientation], Side]:
    """The side every pin faces at each orientation its symbol has a view for."""
    return frozendict(
        {(s.id, p.id, o): turn.side for s in problem.symbols for o, view in s.views.items() for p, turn in zip(s.pins, view.pins, strict=True)}
    )


def blocked_port_ends(
    pg: PagePlacement,
    problem: PlacementProblem,
    net_of: Mapping[PinRef, str],
    sides: Mapping[tuple[str, str, Orientation], Side],
) -> frozendict[str, tuple[XY, ...]]:
    """A box pin of no net draws nothing: only its own point is closed to other nets' wires."""
    boxes = frozenset(s.id for s in problem.symbols if s.box is not None)
    out: dict[str, tuple[XY, ...]] = {}
    for placed in pg.placed:
        for q in placed.pin_xy:
            side = sides.get((placed.sym, q.pin, placed.orient))
            if placed.sym in boxes and PinRef(placed.sym, q.pin) not in net_of and side:
                out[port_key(net_of, PinRef(placed.sym, q.pin))] = ((q.x, q.y),)
    return frozendict(out)


def dealt_pairs(fans: Mapping[str, Fan]) -> frozenset[tuple[str, PinRef, PinRef]]:
    """The (net, upper pin, lower pin) each fan deals from a driver to a leg of one lane.

    The trunk draws that connection (drop, trunk line, drop), so the column draws no wire for it (R1519).
    """
    return frozenset(
        (f.nets[d.pole], d.pin, g.pin)
        for f in fans.values()
        for d in f.drivers
        for g in f.legs
        if g.pole == d.pole < len(f.nets) and (g.column, g.lane) == (d.column, d.lane)
    )


def _page_env(
    pg: PagePlacement,
    cut: CutResult,
    problem: PlacementProblem,
    options: Options,
    obstacles: Sequence[Keep],
) -> RouteEnv:
    net_of = frozendict(pin_nets(problem))
    net_pins = frozendict({n.id: n.pins for n in problem.nets})
    fans = frozendict({f.id: f for f in cut.flow.fans})
    referenced = frozenset(r.net for r in cut.spec.reference_plan)
    sides = pin_sides(problem)
    here = [p for p in cut.spec.pages if p.page == pg.page]  # the router reads this page's trunks only
    arrowed = frozendict(arrow_rows(cut.spec.reference_plan, here, cut.flow.fans))
    lines = frozendict(
        leg_lines(
            pg.trunks,
            fans,
            leg_rows(cut.spec.reference_plan, pg.page),
            leg_fit(options, cut.spec.reference_plan, pg.page),
            (leg_feet(pg.placed, pg.hangings), arrowed, problem.area),
        )
    )
    return RouteEnv(
        pg.page,
        frozendict({p.sym: p for p in pg.placed}),
        _page_columns(cut, pg.page),
        net_of,
        net_pins,
        fans,
        pg.gaps,
        pg.trunks,
        pg.bands,
        cut.flow.cross_links,
        referenced,
        options,
        tuple(obstacles),
        sides,
        problem.area,
        cut.spec.leads,
        blocked_port_ends(pg, problem, net_of, sides),
        dealt_pairs(fans),
        frozendict({pin: row for _, row, pin in lines}),
        lines,
        cut.flow.joined,
        ink=cut.spec.drawn,
        standing=frozendict(arrow_sides(cut.spec.reference_plan, here, cut.flow.fans)),
        carried=cut.spec.carried,
    )


def route_envs(
    placement: Placements,
    cut: CutResult,
    problem: PlacementProblem,
    options: Options,
    obstacles: Sequence[Keep] = (),
) -> tuple[RouteEnv, ...]:
    """One env per placed page, in the placement's order; `obstacles` block cells on every page."""
    splits = frozendict(cut_splits(cut_stands(problem, cut), cut, problem, options))  # the document's: one for all its pages
    return tuple(
        replace(
            _page_env(pg, cut, problem, options, obstacles),
            ledger=(*obstacles, *page_keeps(pg, Stood(outlines=placement.outlines), problem, options, HELD)),
            splits=splits,
        )
        for pg in placement.pages
    )


def z_points(a: XY, b: XY, level: int) -> tuple[XY, ...]:
    """The one Z: a down to `level` in y, across to b's x, on to b."""
    pts = (a, (a[0], level), (b[0], level), b)
    return tuple(p for i, p in enumerate(pts) if i == 0 or p != pts[i - 1])


def z_wire(net: str, page: int, ends: tuple[XY, XY], level: int, kind: WireKind = "straight") -> Wire:
    """A jog, a join, a drop of a crossed bundle: pin to `level` in y, across, on to the pin."""
    return Wire(net, page, z_points(ends[0], ends[1], level), kind)


def withheld(envs: Sequence[RouteEnv], lost: frozenset[LostKey]) -> tuple[RouteEnv, ...]:
    """The page envs with the lost conductors the loop withholds."""
    return tuple(replace(e, lost=lost) for e in envs)
