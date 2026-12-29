"""Stage 4: for each pin with a drawn and an undrawn conductor, where its marker stands (MARKER-FREE-SIDE, M1).

The drawn pairs are `cut_ledger.account`'s ink; the stubs are its references.
"""

from __future__ import annotations

from itertools import permutations, product
from typing import TYPE_CHECKING

from .sides import VERTICAL
from .topology_elements import is_free_sided, netted_pins
from .values import PinRef, RefKind, StandClass

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Iterator, Mapping, Sequence

    from .flow_values import Column, CutResult, End, Fan
    from .sym_values import Sym
    from .values import Orientation, PlacementProblem, Ref

__all__ = ("carried_pins", "column_joins", "cut_splits", "cut_stands", "join_pairs", "mating_stands", "stand_pins")


type Pair = tuple[PinRef, PinRef]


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
) -> dict[PinRef, dict[Orientation, PinRef | None]]:
    """For each pin with a drawn and an undrawn conductor, the pin its marker stands at, by orientation.

    `wired`: drawn pairs, fans, stub pins. Free-sided symbol: the first pin with no drawn conductor on one of `sides` (R829, vertical); else none.
    A one-sided pin has none (None): its marker stands on a leg (ONE-SIDED-PIN).
    """
    pairs, fans, stubbed = wired
    fan_pins = {a.pin for f in fans for a in f.attached}
    paired = {a for a, _ in pairs}
    used = paired | fan_pins
    mixed = (paired & {a for a, b in far_ends if (a, b) not in pairs}) | (fan_pins & set(stubbed))
    syms = {s.id: s for s in symbols}
    out: dict[PinRef, dict[Orientation, PinRef | None]] = {}
    for pin in mixed:
        if (sym := syms.get(pin.sym)) is None:
            continue
        free = (
            [i for i, p in enumerate(sym.pins) if PinRef(pin.sym, p.id) not in (paired if pin in paired else used | set(stubbed))]
            if is_free_sided(sym)
            else []
        )
        out[pin] = {o: next((PinRef(pin.sym, sym.pins[i].id) for i in free if view.pins[i].side in sides), None) for o, view in sym.views.items()}
    return out


def cut_stands(problem: PlacementProblem, cut: CutResult) -> dict[PinRef, dict[Orientation, PinRef | None]]:
    """`stand_pins` of a finished cut, on its one `carried` fact; a join wire is drawn at each pin it ties (R6857)."""
    given_up = {(a.pin, b.pin.sym) for ln in cut.flow.cross_links if ln.tagged for a, b in permutations(ln.ends, 2) if a.pin.sym != b.pin.sym}
    wired = {(a, b) for a, b in cut.spec.drawn if (a, b.sym) not in given_up and (b, a.sym) not in given_up}
    drawn = {*wired, *join_pairs(cut.flow.columns)}
    return stand_pins(problem.facts.far_ends, (drawn, cut.flow.fans, cut.spec.carried), problem.symbols)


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


def cut_splits(stands: Mapping[PinRef, Mapping[Orientation, PinRef | None]], cut: CutResult) -> dict[PinRef, bool]:
    """Each mixed pin with no free side, off every fan: true where its wire turns one grid out (a join or a drawn cross link) (REF-AT-SPLIT)."""
    fanned = {a.pin for f in cut.flow.fans for a in f.attached}
    links = ({a.pin for a in ln.ends} for ln in cut.flow.cross_links if not ln.tagged)
    joined = {pin for c, at in product(cut.flow.columns, (0, -1)) for _, _, pin in _wire_ends(c, at)}  # not a folded member's own pin
    turned = joined.union(*links)
    return {pin: pin in turned for pin, at in stands.items() if pin not in fanned and not any(at.values())}
