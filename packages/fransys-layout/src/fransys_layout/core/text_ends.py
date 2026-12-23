"""Stage 8, where each reference end stands, from the placement alone.

A pin end stands one marker box out from its pin on the pin's turned side. An arrow stands at the
trunk end of its fan in the row of its column; a copy at the start of its fan's trunk on its
page. A tag end that names a column stands at the net's pin nearest that column on its page.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING

from .arrow_reserve import arrow_rows, leg_fit, leg_rows
from .band import abut as band_abut
from .band import lane_line, lane_span, split_stand
from .clearance import Keep, KeepKind, footprint_keeps
from .cut_drawn import cut_splits, cut_stands, mate_ends, mating_stands, wire_only
from .cut_end_rooms import pole_of
from .errors import CoreError
from .geometry import sized, tag_lines_of, tagged
from .leg_lines import leg_feet, leg_lines
from .order import sym_ranks
from .ref_kind import kind_of
from .route_env import body_keeps, pin_sides
from .sides import step_out
from .values import Box, PinRef, RefKind, StandClass

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping, Sequence

    from .arrow_reserve import ArrowEnds
    from .flow_values import CutResult, Fan
    from .outputs import Placed, Placements, Trunk
    from .values import XY, Options, Orientation, PlacementProblem, Ref, RefEnd, Side, Size

PinAt = tuple[int, int, int, "Orientation"]


@dataclass(frozen=True, slots=True)
class MarkEnv:
    """Everything stage 8a reads, looked up once: the pins, trunks, rows and nets of a run."""

    options: Options
    area: Size
    pins: Mapping[tuple[str, str], PinAt]
    sides: Mapping[tuple[str, str, Orientation], Side]
    trunks: Mapping[tuple[int, str], tuple[Trunk, ...]]
    fans: Mapping[str, Fan]
    leads: frozenset[PinRef] = frozenset()
    pin_net: Mapping[tuple[str, str], str] = field(default_factory=dict)
    stands: Mapping[PinRef, Mapping[Orientation, PinRef | None]] = field(
        default_factory=dict
    )  # a mixed pin -> by orientation, the pin its marker stands at
    legs: Mapping[int, Mapping[PinRef, int]] = field(default_factory=dict)  # a page -> its one-sided pins, each with the row of its leg's trunk end
    placed: Mapping[int, tuple[Placed, ...]] = field(default_factory=dict)  # by page, each placed symbol: its footprint and its body keep
    arrowed: ArrowEnds = field(default_factory=dict)  # the page, fan and row of each trunk that stands an arrow at its right end
    keeps: Mapping[int, Sequence[Keep]] = field(default_factory=dict)  # by page, what a marker box keeps clear of
    leg_lines: Mapping[int, Mapping[tuple[str, int, PinRef], tuple[XY, XY, XY]]] = field(
        default_factory=dict
    )  # by page, each leg's line, by (fan, row, pin)
    bands: Mapping[int, tuple[tuple[int, int], ...]] = field(default_factory=dict)  # by page, the solved row bands
    ranks: Mapping[str, int] = field(default_factory=dict)  # a symbol -> its rank; no id text decides an order (RANK-INVARIANCE)
    columns: Mapping[str, tuple[int, ...]] = field(default_factory=dict)  # a column or hub id -> the ranks of its symbols, in cell order
    splits: Mapping[PinRef, bool] = field(
        default_factory=dict
    )  # a mixed pin with no free side, off every fan -> true where its wire turns at the dot
    mating: Mapping[PinRef, PinRef] = field(default_factory=dict)
    mates: Collection[tuple[PinRef, PinRef]] = ()


@dataclass(frozen=True, slots=True)
class Stand:
    x: int
    y: int
    end: PinRef
    orient: Orientation
    side: Side  # the side the marker's box lies on: the turn `Options.marker_facing` gives it
    band: tuple[int, int] | None = None  # the row band a pin's marker box stays in (R1333)
    span: int = 0  # the G from the arrow's lane to the last lane below it at its end: the flag stretches over it (BUNDLE-ARROW)
    mating: bool = False
    aside: bool = False  # True: it stands at a sibling of its end pin (`stood_at`), so the pin's own lead cannot reach it
    blocked: bool = (
        False  # True: the lane end stands where a wire it cannot cross stops it (Trunk.blocked); a marker placed there is REFERENCE_STOOD_BLOCKED
    )
    stood: bool = True  # False: the lane end found no stand at placement (Trunk.stood); the marker is REFERENCE_UNPLACED (layout-0507)


def mark_env(cut: CutResult, placement: Placements, problem: PlacementProblem, options: Options) -> MarkEnv:
    """The lookups of one run; a pin, trunk or column is found by its id."""
    pins, trunks = {}, {}
    for pg in placement.pages:
        for p in pg.placed:
            for q in p.pin_xy:
                pins[(p.sym, q.pin)] = (pg.page, q.x, q.y, p.orient)
        for t in sorted(pg.trunks, key=lambda t: t.row):
            trunks[(pg.page, t.fan)] = (*trunks.get((pg.page, t.fan), ()), t)
    ranks = sym_ranks(problem)
    columns = {c.id: tuple(ranks[cell.sym] for lane in c.lanes for cell in lane.cells) for c in cut.flow.columns} | {
        k: (v,) for k, v in ranks.items()
    }
    fans, arrowed = {f.id: f for f in cut.flow.fans}, arrow_rows(cut.spec.reference_plan, cut.spec.pages, cut.flow.fans)
    legs_by_page = {
        pg.page: leg_lines(
            pg.trunks,
            fans,
            leg_rows(cut.spec.reference_plan, pg.page),
            leg_fit(options, cut.spec.reference_plan, pg.page),
            (leg_feet(pg.placed, pg.hangings), arrowed, problem.area),
        )
        for pg in placement.pages
    }
    rows = {page: {pin: row for _, row, pin in lines} for page, lines in legs_by_page.items()}
    return MarkEnv(
        options,
        problem.area,
        pins,
        pin_sides(problem),
        trunks,
        fans,
        cut.spec.leads,
        {(r.sym, r.pin): n.id for n in problem.nets for r in n.pins},
        (stands := cut_stands(problem, cut)),
        rows,
        {pg.page: pg.placed for pg in placement.pages},
        arrowed,
        leg_lines=legs_by_page,
        bands={pg.page: pg.bands for pg in placement.pages},
        ranks=ranks,
        columns=columns,
        mating=mating_stands(problem),
        mates=mate_ends(problem),
        splits=cut_splits(stands, cut),
    )


def pin_keeps(env: MarkEnv) -> dict[int, list[Keep]]:
    """By page, a point Keep per pin and a segment Keep per lead, owned by its net, and each footprint, owned by its symbol (R845, R920)."""
    out = {pg: [*(Keep("", p.footprint, KeepKind.FOOTPRINT, p.sym) for p in ps), *body_keeps(ps)] for pg, ps in env.placed.items()}
    for (sym, pin), (page, x, y, orient) in env.pins.items():
        if (net := env.pin_net.get((sym, pin))) is None:
            continue
        if PinRef(sym, pin) in env.leads:
            (x1, y1) = step_out(env.sides[(sym, pin, orient)], x, y, env.options.wiring_grid)
            out.setdefault(page, []).append(
                Keep("", Box(min(x, x1), min(y, y1), abs(x1 - x), abs(y1 - y)), KeepKind.WIRE, net, None, None, ((x, y), (x1, y1)))
            )
        else:
            out.setdefault(page, []).extend(footprint_keeps([("", net)], Box(x, y, 0, 0)))
    return out


def bundle_nets(env: MarkEnv, net: str) -> frozenset[str]:
    """The nets a marker of `net` may stand beside: itself, its fan's lanes and those of every fan that meets a symbol its fan meets (R1007)."""
    syms = {a.pin.sym for f in env.fans.values() if net == f.id or net in f.nets for a in f.attached}
    return frozenset({net, *(n for f in env.fans.values() if syms & {a.pin.sym for a in f.attached} for n in f.nets)})


def who(ref: Ref) -> str:
    """The net and kind of a reference, for the message of a refusal."""
    return f"net {ref.net} ({kind_of(ref)})"


def abut(options: Options, side: Side, x: int, y: int, key: tuple[PinRef, str]) -> Stand:
    """The stand whose box has its near edge at (x, y) on `side`; the box turns to face it."""
    ox, oy, turned = band_abut(options, side, x, y, key)
    return Stand(ox, oy, key[0], turned, side)


def stood_at(env: MarkEnv, pin: PinRef) -> PinRef:
    """The pin `pin`'s marker stands at in its placed orientation: itself, or the sibling `env.stands` names."""
    placed = env.pins.get((pin.sym, pin.pin))
    return (env.stands[pin][placed[3]] if placed is not None and pin in env.stands else None) or pin


def _past_dot(env: MarkEnv, xy: PinRef, pin: PinRef, kind: RefKind, side: Side) -> tuple[int, int]:
    """How far a stub at a split pin stands out past the dot of its wire, else (0, 0) (REF-AT-SPLIT)."""
    if xy != pin or kind is not RefKind.STUB or pin not in env.splits:
        return 0, 0
    return split_stand(env.options, side, (pin, "stub"), turns=env.splits[pin])[1]


def pin_stand(env: MarkEnv, pin: PinRef, page: int, ref: Ref) -> Stand:
    """One marker box out from the pin along its turned side, past its lead wire if it has one.

    A mixed pin on a free-sided symbol stands at the pin `env.stands` names for its orientation: the end stays `pin`.
    """
    xy = env.mating[pin] if (at_mate := pin in env.mating and kind_of(ref) is RefKind.STUB) else stood_at(env, pin)
    if (xy.sym, xy.pin) not in env.pins:
        msg = f"marks: {who(ref)} has no placed pin {xy.sym}.{xy.pin}"
        raise CoreError(msg)
    at, x, y, orient = env.pins[(xy.sym, xy.pin)]
    if at != page:
        msg = f"marks: {who(ref)} names {xy.sym}.{xy.pin}, which is placed on another page of the set"
        raise CoreError(msg)
    side = env.sides[(xy.sym, xy.pin, orient)]
    x, y = step_out(side, x, y, env.options.wiring_grid if xy in env.leads else 0)
    dx, dy = _past_dot(env, xy, pin, kind_of(ref), side)
    stand = abut(env.options, side, x + dx, y + dy, (pin, str(kind_of(ref))))
    feet = next((p.footprint for p in env.placed.get(page, ()) if p.sym == xy.sym), None)
    band = None if feet is None else next((b for b in env.bands.get(page, ()) if b[0] <= feet.y < b[1]), None)
    return replace(stand, band=band, mating=at_mate, aside=not at_mate and xy != pin)


def _trunk_of(env: MarkEnv, fan: str, end: RefEnd, ref: Ref) -> tuple[Trunk, ...]:
    if not (found := env.trunks.get((end.page, fan), ())):
        msg = f"marks: {who(ref)}: fan {fan} has no trunk"
        raise CoreError(msg)
    return found


def _named(ref: Ref, end: RefEnd) -> PinRef:
    """The pin an arrow, copy or stub end names; stage 4 fills it, so none is a plan it cannot make."""
    if end.pin is None:
        msg = f"marks: {who(ref)}: the end names no pin; stage 4 fills it"
        raise CoreError(msg)
    return end.pin


def arrow_stand(env: MarkEnv, ref: Ref, end: RefEnd, index: int) -> Stand:
    """The right end of the fan's trunk in the end's row for the first end, else its left end."""
    trunks = [t for t in _trunk_of(env, ref.net, end, ref) if t.row == end.row]
    if not trunks:
        msg = f"marks: {who(ref)}: no trunk in row {end.row}"
        raise CoreError(msg)
    return _lane_stand(env, trunks[0], (_named(ref, end), str(kind_of(ref))), int(index != 0))


def _reach_x(t: Trunk, pin: PinRef, lane: int, side: int, placed: int) -> int:
    """The x of the lane's end when `pin` is its outermost live tap (`Trunk.reach`, R3982); the placed x where it has no entry (R3990)."""
    return next((r.end for r in t.reach if (r.pin, r.lane, r.side) == (pin, lane, side)), placed)


def _lane_stand(env: MarkEnv, t: Trunk, key: tuple[PinRef, str], index: int) -> Stand:
    """The stand at the end of the lane of the pin's pole: an arrow's, or a bundle's cross-document stub (R1338)."""
    side = env.options.arrow_sides[int(index != 0)]
    fan = env.fans.get(t.fan)
    pole = pole_of(fan, key[0]) if fan is not None else 0
    x0, x1, y, stood = lane_line(t, pole, env.options.wiring_grid)
    x0, x1 = _reach_x(t, key[0], pole, 0, x0), _reach_x(t, key[0], pole, 1, x1)
    span = lane_span(t, pole, env.options.wiring_grid, right=side == "E")
    blocked = t.blocked[pole][side == "E"] if t.blocked else False
    return replace(abut(env.options, side, x1 if side == "E" else x0, y, key), stood=stood[side == "E"], blocked=blocked, span=max(span, 0))


def _fan_of(env: MarkEnv, ref: Ref) -> Fan:
    """The fan that carries the ref's net; a net in no fan is an error."""
    fan = next((f for f in env.fans.values() if ref.net in f.nets), None)
    if fan is None:
        msg = f"marks: {who(ref)}: net {ref.net} is in no fan"
        raise CoreError(msg)
    return fan


def _own_lane_stand(env: MarkEnv, ref: Ref, trunk: Trunk, key: tuple[PinRef, str]) -> Stand:
    """A bundled stub with no leg line stands at the end of its own pole's lane (R1938); a pole with no lane end is an error."""
    fan = _fan_of(env, ref)
    pole = pole_of(fan, key[0])
    if not trunk.lane_ends[pole]:
        msg = f"marks: {who(ref)}: pole {pole} of the bundle has no lane end for the stub at {key[0].sym}.{key[0].pin}; "
        msg += "give the pole a pin on this page"
        raise CoreError(msg)
    return _lane_stand(env, trunk, key, 0)


def leg_stand(env: MarkEnv, ref: Ref, end: RefEnd, row: int) -> Stand:
    """A one-sided pin's marker stands at the end of its leg, below the bundle (ONE-SIDED-PIN)."""
    fan = _fan_of(env, ref).id
    trunks = [t for t in _trunk_of(env, fan, end, ref) if t.row == row]
    if not trunks:
        msg = f"marks: {who(ref)}: no trunk in row {row}"
        raise CoreError(msg)
    pin = _named(ref, end)
    x, y = env.leg_lines[end.page][fan, row, pin][-1]
    return abut(env.options, "S", x, y, (pin, str(kind_of(ref))))


def _end_trunk(env: MarkEnv, at: tuple[int, str | None], row: int | None) -> Trunk | None:
    """The fan's trunk in the end's own row, else its first trunk on the page."""
    found = env.trunks.get(at, ())
    return next((t for t in found if t.row == row), next(iter(found), None))


def pinned_stand(env: MarkEnv, ref: Ref, end: RefEnd) -> Stand:
    """A stub stands below its lane (LEG), else at the trunk end of its fan (TRUNK_END), else at its boundary pin (ONE-SIDED-PIN)."""
    fan = next((f.id for f in env.fans.values() if ref.net in f.nets), None)
    bundled = kind_of(ref) in (RefKind.STUB, RefKind.COPY) and fan is not None and env.fans[fan].bundled
    match end.stand:
        case StandClass.LEG if end.row is not None and end.pin in env.legs.get(end.page, {}):
            return leg_stand(env, ref, end, end.row)
        case StandClass.TRUNK_END if (trunk := _end_trunk(env, (end.page, fan), end.row)) is not None and end.pin not in env.leads:
            key = (_named(ref, end), str(kind_of(ref)))
            return _own_lane_stand(env, ref, trunk, key) if bundled else _lane_stand(env, trunk, key, 0)
    pin = _named(ref, end)
    if wire_only(pin, end.far, env.mates):
        env = replace(env, mating={p: q for p, q in env.mating.items() if p != pin})
    return pin_stand(env, pin, end.page, ref)


def legless_pins(env: MarkEnv, refs: Sequence[Ref]) -> tuple[PinRef, ...]:
    """The pins of the stub ends of class LEG that no leg line reaches: the loop hands them to the next cut as trunk ends (MARKER-FREE-SIDE)."""
    return tuple(
        e.pin
        for r in refs
        if kind_of(r) is RefKind.STUB
        for e in r.ends
        if e.pin and e.stand is StandClass.LEG and e.row is not None and e.pin not in env.legs.get(e.page, {})
    )


def end_stand(env: MarkEnv, ref: Ref, end: RefEnd, index: int) -> Stand:
    """Where one end of a reference stands; the rule is the reference kind's. Its box is the one for the lines its ledger end holds (R1598)."""
    if kind_of(ref) is RefKind.TAG:
        env = replace(env, options=tagged(env.options, tag_lines_of(env.options, len(ref.ends)), (end.pin, end.also, end.far)))
    elif end.pin is not None:
        env = replace(env, options=sized(env.options, (end.pin, str(kind_of(ref))), end.also, end.far))
    match kind_of(ref):
        case RefKind.ARROW:
            return arrow_stand(env, ref, end, index)
        case RefKind.TAG:  # a tag end stands at the pin stage 4 named for it
            return pin_stand(env, _named(ref, end), end.page, ref)
        case RefKind.COPY | RefKind.STUB:
            return pinned_stand(env, ref, end)
