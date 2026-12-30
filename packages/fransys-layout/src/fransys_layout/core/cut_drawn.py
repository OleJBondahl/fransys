"""Stage 4: for each pin with a drawn and an undrawn conductor, where its marker stands (MARKER-FREE-SIDE, M1).

The drawn pairs are `cut_ledger.account`'s ink; the stubs are its references.
"""

from __future__ import annotations

from itertools import pairwise, permutations, product
from typing import TYPE_CHECKING

from fransys_model.kernel import UnionFind

from .band import split_aside
from .cut_pieces import tied
from .flow_values import lane_pair
from .geometry import marker_box_at, sized, tag_lines_of, tagged
from .pack_row import solved_pins
from .ref_kind import kind_of, pin_led
from .sides import VERTICAL
from .topology_elements import is_free_sided, netted_pins
from .values import Leg, PinRef, RefKind, StandClass

if TYPE_CHECKING:
    from collections.abc import Collection, Container, Iterable, Iterator, KeysView, Mapping, Sequence

    from .flow_values import Column, CrossLink, CutResult, End, Fan
    from .sym_values import Sym, Turned
    from .values import Options, Orientation, PlacementProblem, Ref, RefEnd, Side

__all__ = ("carried_pins", "column_joins", "cut_splits", "cut_stands", "homed", "join_pairs", "lane_pairs", "mating_stands", "stand_pins")


type Pair = tuple[PinRef, PinRef]
type _End = tuple[PinRef, str, RefEnd, int]  # a leg's pin, kind, reference end and count of ends
type _Outer = tuple[int, int, int]  # the leg outside the next: its pin's spot, how far past it runs, its box's bottom


def mate_ends(problem: PlacementProblem) -> frozenset[Pair]:
    """Each mated pin with its partner, both ways."""
    return frozenset((a, b) for x, y in (*problem.facts.mates, *problem.facts.mated_out) for a, b in ((x, y), (y, x)))


def pin_nets(problem: PlacementProblem) -> dict[PinRef, str]:
    """The net of each pin; a pin of a required group with none (a terminal's other side) takes its symbol's, a mated pin one of its own."""
    net_of = netted_pins(problem)
    by_sym = {p.sym: n for p, n in net_of.items()}
    mated = {a for a, _ in mate_ends(problem)}
    bare = [p for g in problem.facts.groups for p in g if p not in net_of and (p.sym in by_sym or p in mated)]
    return net_of | {p: by_sym.get(p.sym, f"{p.sym}.{p.pin}") for p in bare}


def wire_only(pin: PinRef, far: Sequence[PinRef], mates: Collection[Pair]) -> bool:
    """True for a stub that names wires and no mate: it stands on the wire side of its pin, never at the mating port."""
    return bool(far) and not any((pin, f) in mates for f in far)


def mating_stands(problem: PlacementProblem) -> dict[PinRef, PinRef]:
    """Each mated pin whose symbol has a mating port and whose conductor to its mate partner is a stub: that port."""
    port = {PinRef(s.id, q.id): PinRef(s.id, q.mating) for s in problem.symbols for q in s.pins if q.mating}
    far = set(problem.facts.far_ends)
    return {a: port[a] for a, b in mate_ends(problem) if a in port and (a, b) in far}


def stand_pins(
    far_ends: Collection[Pair],
    wired: tuple[Collection[Pair], Collection[Fan], Collection[PinRef]],
    symbols: Sequence[Sym],
    sides: Collection[str] = VERTICAL,
    *,
    lanes: Collection[Pair],
) -> dict[PinRef, dict[Orientation, PinRef | None]]:
    """For each pin with a drawn and an undrawn conductor, the pin its marker stands at, by orientation.

    `wired`: drawn pairs, fans, stub pins; `lanes`: `lane_pairs`. Free-sided symbol: the pin itself if its drawn conductors all leave a sibling,
    else the first with no conductor and no lane wire, on one of `sides` (R829, vertical); else none. One-sided: None, a leg (ONE-SIDED-PIN).
    """
    pairs, fans, stubbed = wired
    fan_pins = {a.pin for f in fans for a in f.attached}
    paired = {a for a, _ in pairs}
    used = paired | fan_pins | set(stubbed)
    mixed = (paired & {a for a, b in far_ends if (a, b) not in pairs}) | (fan_pins & set(stubbed))
    left = {a for a, _ in lanes}
    # a lane that is a drawn pair draws that pair alone, so it does not reach the partner's symbol
    reached = {(a.sym, b.sym) for a, b in lanes if (a, b) not in pairs}
    alone = paired - left - fan_pins - {a for a, b in pairs if (a.sym, b.sym) not in reached}
    syms = {s.id: s for s in symbols}
    return {p: _stands(p, syms[p.sym], paired if p in paired else used, (left, alone), sides) for p in mixed if p.sym in syms}


def _stands(
    pin: PinRef, sym: Sym, drawn: Collection[PinRef], lanes: tuple[set[PinRef], set[PinRef]], sides: Collection[str]
) -> dict[Orientation, PinRef | None]:
    """`stand_pins` of one pin; `lanes`: the ports a lane wire leaves, and the pins whose drawn wires all leave a sibling."""
    own = pin if pin in lanes[1] else None  # its drawn wires all leave a sibling, so it is free for its own marker
    ports = [PinRef(pin.sym, p.id) for p in sym.pins] if is_free_sided(sym) else []
    free = [i for i, r in enumerate(ports) if r == own or (r not in drawn and r not in lanes[0])]
    tried = [*(i for i in free if sym.pins[i].id == pin.pin), *free]  # the pin itself first
    return {o: next((PinRef(pin.sym, sym.pins[i].id) for i in tried if view.pins[i].side in sides), None) for o, view in sym.views.items()}


def cut_stands(problem: PlacementProblem, cut: CutResult) -> dict[PinRef, dict[Orientation, PinRef | None]]:
    """`stand_pins` of a finished cut, on its one `carried` fact; a join wire is drawn at each pin it ties (R6857)."""
    given_up = {(a.pin, b.pin.sym) for ln in cut.flow.cross_links if ln.tagged for a, b in permutations(ln.ends, 2) if a.pin.sym != b.pin.sym}
    wired = {(a, b) for a, b in cut.spec.drawn if (a, b.sym) not in given_up and (b, a.sym) not in given_up}
    drawn = {*wired, *join_pairs(cut.flow.columns)}
    lanes = lane_pairs(cut.flow.columns, pin_nets(problem))
    return stand_pins(problem.facts.far_ends, (drawn, cut.flow.fans, cut.spec.carried), problem.symbols, lanes=lanes)


def lane_pairs(columns: Iterable[Column], net_of: Mapping[PinRef, str]) -> KeysView[Pair]:
    """Each lane wire of `columns` as the pin pair it leaves, both ways."""
    cells = (pair for col in columns for lane in col.lanes for pair in pairwise(lane.cells))
    return dict.fromkeys(pair for a, b in cells if not isinstance(ends := lane_pair(a, b, net_of), str) for pair in permutations(ends, 2)).keys()


def homed(problem: PlacementProblem, fans: Iterable[Fan], links: Iterable[CrossLink], columns: Iterable[Column] = ()) -> list[Pair]:
    """Each conductor on the pins a fan or link holds: another counts at the first of them that nodes (R7446) and lane wires tie it to."""
    held = {a.pin for ends in (*(f.attached for f in fans), *(x.ends for x in links)) for a in ends}
    group: UnionFind[PinRef] = UnionFind()
    for tie in (*lane_pairs(columns, pin_nets(problem)), *tied(problem.symbols)):
        group.union_all(tie)
    home = {p: at for pins in group.groups().values() if (at := next((p for p in pins if p in held), None)) for p in pins if p not in held}
    return [(home.get(a, a), home.get(b, b)) for a, b in problem.facts.far_ends]


def carried_pins(refs: Sequence[Ref], ink: Collection[Pair], mated: Collection[PinRef] = ()) -> frozenset[PinRef]:
    """The pins whose every conductor leaves by a stub standing at the pin (JOINTS): no trunk taps them.

    A stub names each undrawn conductor of its pin, so a pair of `ink` there is one that stays; a `mated` pin's stub names the mate and
    carries no wire, so it keeps its tap. Computed once (`Account.carried`).
    """
    inked = {p for pair in ink for p in pair} | set(mated)
    return frozenset(e.pin for r in refs if r.kind is RefKind.STUB for e in r.ends if e.stand is StandClass.PIN and e.pin and e.pin not in inked)


def _wire_ends(col: Column, at: int) -> Iterator[tuple[int, End, PinRef]]:
    """(lane, end, pin) of each pinned join or fan end of a column's heads (`at` 0) or feet (-1)."""
    return ((i, end, end.pin) for i, end in enumerate(col.feet if at else col.heads) if end.pin and end.kind in {"join", "fan"})


def column_joins(columns: Iterable[Column]) -> list[frozenset[PinRef]]:
    """The pins one column's join wire ties, per net: its fan end, and each folded member's join with the member's own pin (R6857)."""
    found: list[frozenset[PinRef]] = []
    for col, at in product(columns, (0, -1)):
        tied: dict[str | None, set[PinRef]] = {}
        for i, end, pin in _wire_ends(col, at):
            pins = tied.setdefault(end.net, set())
            pins.add(pin)
            if end.is_join and end.net:
                cell = col.lanes[i].cells[at]
                if own := cell.bottom_pin if at else cell.top_pin:
                    pins.add(PinRef(cell.sym, own))
        found += map(frozenset, tied.values())
    return found


def join_pairs(columns: Iterable[Column]) -> Iterator[tuple[PinRef, PinRef]]:
    """Every ordered pin pair a join wire of `column_joins` ties."""
    return (pair for tied in column_joins(columns) for pair in permutations(tied, 2))


def cut_splits(
    stands: Mapping[PinRef, Mapping[Orientation, PinRef | None]], cut: CutResult, problem: PlacementProblem, options: Options
) -> dict[PinRef, Mapping[Orientation, Leg]]:
    """Each pin with no free side whose reference splits off its wire at a dot: its leg, way 0 where the wire turns there (REF-AT-SPLIT)."""
    fanned = {a.pin for f in cut.flow.fans for a in f.attached}
    linked = {a.pin for ln in cut.flow.cross_links if not ln.tagged for a in ln.ends}
    turned = linked | {pin for c, at in product(cut.flow.columns, (0, -1)) for _, _, pin in _wire_ends(c, at)}  # not a folded member's own pin
    own = {pin: pin in turned for pin, at in stands.items() if pin not in fanned and not any(at.values())}
    led = {e.pin for r in cut.spec.reference_plan for e in r.ends if e.pin and pin_led(kind_of(r), e.stand)}
    free = {s.id for s in problem.symbols if is_free_sided(s)}
    named = {(e.pin, o.pin) for r in cut.spec.reference_plan for e, o in permutations(r.ends, 2)}
    lost = {a for a, b in cut.spec.drawn if (a, b) in named}  # a reference stands for a drawn conductor: the pin's wires are the fallback's
    wired = {a for a, _ in cut.spec.drawn} | {p for r in cut.spec.reference_plan if r.kind is RefKind.ARROW for e in r.ends for p in (e.pin, *e.also)}
    trunked = {a.pin for f in cut.flow.fans if f.id not in cut.row_tags for a in f.attached}  # a wrapped fan has no drawn wire
    tied = {a for a, b in join_pairs(cut.flow.columns) if (a, b) not in named}  # a lead on a pin a join wire holds splits off it too
    laned = {a for a, b in lane_pairs(cut.flow.columns, pin_nets(problem)) if (a, b) not in named}  # and on a pin a lane wire holds (R7477)
    led_on = {p: p in turned for p in led & (tied | linked & wired - lost)} | dict.fromkeys(led & (trunked & wired - lost | laned), False)
    turns = own | {p: v for p, v in led_on.items() if not (any(stands[p].values()) if p in stands else p.sym in free and p not in laned)}
    return _outward(turns, cut.spec.reference_plan, problem.symbols, solved_pins(cut.blocks.blocks, cut.flow.columns, options), options)


def _leg_ends(refs: Iterable[Ref], turns: Container[PinRef]) -> dict[PinRef, _End]:
    """The reference end each split pin's leg goes to, a led one before another: a pin with no reference end has no leg."""
    found = [(pin_led(k := kind_of(r), e.stand), (e.pin, str(k), e, len(r.ends))) for r in refs for e in r.ends if e.pin and e.pin in turns]
    return {end[0]: end for led in (False, True) for is_led, end in found if is_led is led}


def _outward(
    turns: Mapping[PinRef, bool], refs: Iterable[Ref], symbols: Sequence[Sym], solved: Collection[PinRef], options: Options
) -> dict[PinRef, Mapping[Orientation, Leg]]:
    """Each split pin's leg per orientation: +1 where the layout solves the pin's pitch, which holds the box; else `_stepped`."""
    ends = _leg_ends(refs, turns)
    out: dict[PinRef, dict[Orientation, Leg]] = {}
    for sym in symbols:
        split = [(i, pin) for i, q in enumerate(sym.pins) if (pin := PinRef(sym.id, q.id)) in ends]
        fixed = [(i, p) for i, p in split if p not in solved]
        for orient, view in sym.views.items():
            legs = {p: Leg(0 if turns[p] else 1) for _, p in split if p in solved} | _stepped(view, fixed, turns, ends, options)
            for pin, leg in legs.items():
                out.setdefault(pin, {})[orient] = leg
    return {pin: frozendict(legs) for pin, legs in out.items()}


def _stepped(
    view: Turned, split: Sequence[tuple[int, PinRef]], turns: Mapping[PinRef, bool], ends: Mapping[PinRef, _End], options: Options
) -> dict[PinRef, Leg]:
    """The pins with a pitch of their own: each side's legs go outward from its middle, outermost first."""
    spots = {pin: (view.pins[i].side, view.pins[i].dx if view.pins[i].side in VERTICAL else view.pins[i].dy) for i, pin in split}
    out: dict[PinRef, Leg] = {}
    for side in {side for side, _ in spots.values()}:
        row = {at: pin for pin, (where, at) in spots.items() if where == side}
        low = {at for at in row if 2 * sum(other < at for other in row) < len(row) - 1}
        for way, outermost, half in ((-1, min, low), (1, max, row.keys() - low)):
            outer = None
            while half:
                half.remove(at := outermost(half))
                pin = row[at]
                out[pin], outer = _step(options, side, ends[pin], (at, 0 if turns[pin] else way), outer)
    return out


def _step(options: Options, side: Side, end: _End, spot: tuple[int, int], outer: _Outer | None) -> tuple[Leg, _Outer]:
    """The leg of the pin at `spot` (place, way): a box that would reach the outer pin's wire goes past it, its row below that box."""
    (pin, kind, ref_end, n), (at, way), grid = end, spot, options.wiring_grid
    key, names = (pin, kind), (ref_end.also, ref_end.far)
    fit = tagged(options, tag_lines_of(options, n), (pin, *names)) if kind == "tag" else sized(options, key, *names)
    box = marker_box_at(0, 0, fit, options.marker_facing[side], key)
    wide, deep = (box.w, box.h) if side in VERTICAL else (box.h, box.w)
    (out_at, out_past, bottom), past, rows = outer or (0, 0, 0), 0, 1
    if outer and way and split_aside(wide, grid) + wide // 2 >= abs(out_at - at):
        past, rows = abs(out_at - at) + out_past, bottom // grid + 1
    return Leg(way, past, rows), (at, past, (rows + 1) * grid + deep)
