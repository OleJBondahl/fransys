"""The reference that stands in for each conductor the router lost (REFERENCE-PAIR)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .net_keys import net_of_key
from .outputs import Refused
from .ref_ids import allotted
from .values import Finding, Ref, RefEnd, RefKind

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from .flow_values import CutResult
    from .outputs import Placements
    from .values import PlacementProblem


def fallback(cut: CutResult, placement: Placements, lost: Iterable[Refused]) -> tuple[Ref, ...]:
    """A tag pair on the two pins of each lost link or jog, a one-sided stub at the pin of a lost drop (A15)."""
    page_of = {p.sym: pg.page for pg in placement.pages for p in pg.placed}
    column_of = {c.sym: col.id for col in cut.flow.columns for lane in col.lanes for c in lane.cells}
    out: list[Ref] = []
    for r in lost:
        two = len(r.ends) > 1
        ends = tuple(RefEnd(page_of[p.sym], column_of.get(p.sym) if two else None, p) for p in r.ends)
        out.append(Ref(net_of_key(r.net), RefKind.TAG if two else RefKind.STUB, ends, 0))
    return allotted(out, len(cut.spec.reference_plan))


def handed(cut: CutResult, placement: Placements, problem: PlacementProblem, drawn: Iterable[Ref]) -> tuple[Ref, ...]:
    """The fallback references of the links `widen` handed to the cut (`Net.tagged`) that a ref of `drawn` stands for: announced like the loop's."""
    shown = {(r.net, frozenset(e.pin for e in r.ends)) for r in drawn}
    refs = fallback(cut, placement, (Refused(n.id, t) for n in problem.nets for t in n.tagged))
    return tuple(r for r in refs if (r.net, frozenset(e.pin for e in r.ends)) in shown)


def announced(refs: Sequence[Ref], apart: Sequence[Refused] = ()) -> tuple[Finding, ...]:
    """One INFO WIRE_AS_REFERENCE per reference of a lost conductor, naming the net and the pins it stands at.

    A reference at the pins of an `apart` pair stands for a join the cut left: no route was lost there, so none is announced.
    """
    joined = {(net_of_key(a.net), frozenset(a.ends)) for a in apart}
    lost = {k: r for r in refs if (k := (r.net, frozenset(e.pin for e in r.ends))) not in joined}  # a pair two inputs hold says it once
    out = []
    for ref in lost.values():
        pins = ", ".join(f"{e.pin.sym}.{e.pin.pin}" for e in ref.ends if e.pin)
        text = f"net {ref.net} has no free path between {pins}, so it is drawn as a reference at each"
        out.append(Finding("WIRE_AS_REFERENCE", text, ref.ends[0].page, ref.net))
    return tuple(out)
