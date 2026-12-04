"""Stage 4: for each pin with a drawn and an undrawn conductor, where its marker stands (MARKER-FREE-SIDE, M1).

The drawn pairs are `cut_ledger.account`'s ink; the stubs are its references.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .sides import VERTICAL
from .topology_elements import is_free_sided
from .values import PinRef, RefKind, StandClass

if TYPE_CHECKING:
    from collections.abc import Collection, Sequence

    from .flow_values import CutResult, Fan
    from .sym_values import Sym
    from .values import Orientation, PlacementProblem, Ref

__all__ = ("carried_pins", "cut_stands", "mating_stands", "stand_pins")


type Pair = tuple[PinRef, PinRef]


def mating_stands(problem: PlacementProblem) -> dict[PinRef, PinRef]:
    """Each mated pin whose symbol has a mating port and whose conductor to its mate partner is a stub: that port.

    The one home of "a stub naming the mate partner stands at the mating port"; a wire's tag stays on the wire side.
    """
    port = {PinRef(s.id, q.id): PinRef(s.id, q.mating) for s in problem.symbols for q in s.pins if q.mating}
    far = set(problem.facts.far_ends)
    return {a: port[a] for x, y in (*problem.facts.mates, *problem.facts.mated_out) for a, b in ((x, y), (y, x)) if a in port and (a, b) in far}


def stand_pins(
    far_ends: Collection[Pair], wired: tuple[Collection[Pair], Collection[Fan], Collection[PinRef]], symbols: Sequence[Sym]
) -> dict[PinRef, dict[Orientation, PinRef | None]]:
    """For each pin with a drawn and an undrawn conductor, the pin its marker stands at, by orientation.

    `wired`: drawn pairs, fans, stub pins. Free-sided symbol: the first pin with no drawn conductor on a vertical side (R829); else none.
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
        out[pin] = {o: next((PinRef(pin.sym, sym.pins[i].id) for i in free if view.pins[i].side in VERTICAL), None) for o, view in sym.views.items()}
    return out


def cut_stands(problem: PlacementProblem, cut: CutResult) -> dict[PinRef, dict[Orientation, PinRef | None]]:
    """`stand_pins` of a finished cut, on its one `carried` fact (the cut ledger computes it once)."""
    return stand_pins(problem.facts.far_ends, (cut.spec.drawn, cut.flow.fans, cut.spec.carried), problem.symbols)


def carried_pins(refs: Sequence[Ref], ink: Collection[Pair], mated: Collection[PinRef]) -> frozenset[PinRef]:
    """The pins whose every conductor leaves by a stub standing at the pin (CUTNET-INK-ONLY): no trunk taps them.

    A stub names each undrawn conductor of its pin, so a pair of `ink` at the pin is the one that does not leave. The cut ledger
    computes this once (`Account.carried`); the router reads it. A `mated` pin is never carried: its stub names the mate, its tap stays.
    """
    inked = {p for pair in ink for p in pair} | set(mated)
    return frozenset(e.pin for r in refs if r.kind is RefKind.STUB for e in r.ends if e.stand is StandClass.PIN and e.pin and e.pin not in inked)
