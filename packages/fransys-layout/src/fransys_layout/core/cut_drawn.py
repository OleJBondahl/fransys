"""Stage 4: for each pin with a drawn and an undrawn conductor, where its marker stands (MARKER-FREE-SIDE, M1).

The drawn pairs are `cut_ledger.account`'s ink; the stubs are its references.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .sides import VERTICAL
from .topology_elements import is_free_sided
from .values import PinRef, RefKind, StandClass

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping, Sequence

    from .flow_values import CutResult, Fan, FlowGraph
    from .sym_values import Sym
    from .values import Orientation, PlacementProblem, Ref

__all__ = ("carried_pins", "column_joins", "cut_splits", "cut_stands", "stand_pins")


type Pair = tuple[PinRef, PinRef]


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
    fan_pins = {a.pin for f in fans for a in (*f.drivers, *f.legs)}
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
    """`stand_pins` of a finished cut, on its one `carried` fact (the cut ledger computes it once)."""
    return stand_pins(problem.facts.far_ends, (cut.spec.drawn, cut.flow.fans, cut.spec.carried), problem.symbols)


def carried_pins(refs: Sequence[Ref], ink: Collection[Pair]) -> frozenset[PinRef]:
    """The pins whose every conductor leaves by a stub standing at the pin (G06-WIRES): no trunk taps them.

    A stub names each undrawn conductor of its pin, so a pair of `ink` at the pin is the one that does not leave. The cut ledger
    computes this once (`Account.carried`); the router reads it.
    """
    inked = {p for pair in ink for p in pair}
    return frozenset(e.pin for r in refs if r.kind is RefKind.STUB for e in r.ends if e.stand is StandClass.PIN and e.pin and e.pin not in inked)


def column_joins(flow: FlowGraph) -> list[frozenset[PinRef]]:
    """The pins one column's join wire ties to its fan end, per net: a folded member's join (layout-0482)."""
    found: list[frozenset[PinRef]] = []
    for side in (s for col in flow.columns for s in (col.heads, col.feet)):
        ends = [e for e in side if e.pin and e.kind in {"join", "fan"}]
        found += [frozenset(e.pin for e in ends if e.net == net and e.pin) for net in dict.fromkeys(e.net for e in ends)]
    return found


def cut_splits(stands: Mapping[PinRef, Mapping[Orientation, PinRef | None]], cut: CutResult) -> dict[PinRef, bool]:
    """Each mixed pin with no free side, off every fan: true where its wire turns one grid out (it is in a join) (REF-AT-SPLIT)."""
    fanned = {a.pin for f in cut.flow.fans for a in (*f.drivers, *f.legs)}
    turned = set().union(*column_joins(cut.flow))
    return {pin: pin in turned for pin, at in stands.items() if pin not in fanned and not any(at.values())}
