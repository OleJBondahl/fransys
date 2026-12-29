"""Which far pins each reference end names (R1581, R6656)."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from .cut_drawn import mate_ends
from .values import Ref, RefEnd, RefKind, StandClass

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Mapping, Sequence

    from .values import PinRef, PlacementProblem

type Pair = tuple[PinRef, PinRef]


def _mate_stubs(problem: PlacementProblem, where: Mapping[str, int], ink: Collection[Pair], stubs: Sequence[Ref]) -> list[Ref]:
    """A stub at each pin whose mate no stub names: an anchor, arrow, tag or copy carries the pin's wires, never its mate."""
    mates, held = mate_ends(problem), {e.pin for r in stubs for e in r.ends}
    net_of = {p: n.id for n in problem.nets for p in n.pins}
    bare = dict.fromkeys(a for a, b in problem.facts.far_ends if (a, b) in mates and (a, b) not in ink and a.sym in where and a not in held)
    return [Ref(net_of.get(p, f"{p.sym}.{p.pin}"), RefKind.STUB, (RefEnd(where[p.sym], None, p),), 0) for p in bare]


def _named(refs: Sequence[Ref], problem: PlacementProblem, ink: Collection[Pair]) -> list[Ref]:
    """Each stub end names the far pin of every undrawn conductor at its pin (and at the pins it also stands for): one box, a line each (R1581).

    A mate and a wire never share a box: the mate's stands at the mating port, the wire's on the wire side, and a symbol's wire has none.
    """
    mates = mate_ends(problem)
    undrawn = [p for p in problem.facts.far_ends if p not in ink]
    symbols = {a.pin for a in problem.anchors} & {a for a, b in undrawn if (a, b) in mates}
    told = _with_far_of(refs, RefKind.STUB, [(a, b) for a, b in undrawn if (a, b) in mates or a not in symbols])
    out: list[Ref] = []
    for ref in told:
        ends: list[RefEnd] = []
        for end in ref.ends:
            mate = tuple(f for f in end.far if any((p, f) in mates for p in (end.pin, *end.also)))
            wire = tuple(f for f in end.far if f not in mate)
            if ref.kind is RefKind.STUB and mate and wire:
                ends.append(replace(end, far=mate))
                out.append(replace(ref, ends=(replace(end, far=wire, stand=StandClass.PIN),)))
            else:
                ends.append(end)
        out.append(replace(ref, ends=tuple(ends)))
    return out


def _told(planned: Sequence[Ref], problem: PlacementProblem, where: Mapping[str, int]) -> list[Ref]:
    """`planned` with each tag end naming its pin's wires, not its mate, to far pins in no page of the set: no stub there (TAG-NAMES-FAR-END)."""
    mates = mate_ends(problem)
    return _with_far_of(planned, RefKind.TAG, [p for p in problem.facts.far_ends if p[1].sym not in where and p not in mates])


def _told_pins(planned: Sequence[Ref]) -> set[PinRef]:
    """The pins where a tag end names a far pin out of the set: the tag carries that conductor, so no stub stands there."""
    return {e.pin for r in planned if r.kind is RefKind.TAG for e in r.ends if e.pin and e.far}


def _with_far_of(refs: Sequence[Ref], kind: RefKind, undrawn: Iterable[Pair]) -> list[Ref]:
    """`refs` with each end of a `kind` reference naming the far pins `undrawn` gives its pin and the pins it also stands for."""
    far: dict[PinRef, list[PinRef]] = {}
    for near, one in undrawn:
        far.setdefault(near, []).append(one)
    return [replace(r, ends=tuple(_with_far(e, far) for e in r.ends)) if r.kind is kind else r for r in refs]


def _with_far(end: RefEnd, undrawn: Mapping[PinRef, Sequence[PinRef]]) -> RefEnd:
    """`end` with the undrawn far pins of its pin, then of each pin it also stands for."""
    pins = (end.pin, *end.also)
    return replace(end, far=tuple(dict.fromkeys(far for pin in pins for far in undrawn.get(pin, ()))))
