"""CORE-ACCOUNT: after the last round, every directed conductor end is drawn as a wire or named by one stub that stands (CL1, R2650).

A wire joins the two pins of an end when the router's pieces (`PageRoutes.pieces`) and the ports one node ties put them in one piece.
Any other end is NAMED when the piece of its near pin holds a pin that a placed marker, an anchor, a fan lane or a join stands at or for.
Each end is in exactly one state.
"""

from __future__ import annotations

from collections import Counter
from typing import TYPE_CHECKING

from fransys_model.kernel import UnionFind

from .cut_drawn import mate_ends
from .cut_ledger import standing
from .cut_pieces import key, tied
from .values import Carrier, Finding, PinRef, RefKind

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Mapping, Sequence

    from .flow_values import CutResult
    from .outputs import Marker, Placements
    from .values import PlacementProblem, Ref
    from .widen import Round

__all__ = ("account_findings", "end_carriers", "unaccounted")

type Pair = tuple[PinRef, PinRef]


def _joined(pieces: Iterable[Sequence[PinRef]]) -> UnionFind[str]:
    joined: UnionFind[str] = UnionFind()
    for piece in pieces:
        for pin in piece[1:]:
            joined.union(key(piece[0]), key(pin))
    return joined


def _placed_ends(refs: Iterable[Ref], markers: Collection[Marker]) -> list[list[PinRef]]:
    """The pins of each TAG, ARROW or STUB reference, only for the ends that a placed marker stands for (R4873).

    A marker belongs to an end when it has its Ref's `id` and kind, and names its pin.
    """
    return [
        [
            p
            for e in r.ends
            if e.pin and any(m.ref == r.id and m.kind is r.kind and e.pin in (m.end, *m.also) for m in markers)
            for p in (e.pin, *e.also)
        ]
        for r in refs
        if r.kind in {RefKind.TAG, RefKind.ARROW, RefKind.STUB}
    ]


def _carrier(
    near: PinRef,
    far: PinRef,
    joined: tuple[UnionFind[str], UnionFind[str]],
    stub: tuple[Collection[str], Collection[tuple[str, PinRef]], Collection[tuple[str, PinRef]]],
    mates: Collection[Pair],
) -> Carrier | None:
    wired, reffed = joined
    carried, named, lanes = stub
    root = wired.find(key(near))
    if root == wired.find(key(far)):
        return Carrier.WIRE
    if reffed.find(key(near)) == reffed.find(key(far)):
        return Carrier.ARROW
    end = (root, far)
    if (root in carried and (near, far) not in mates) or end in named or (end in lanes and (wired.find(key(far)), near) in named):
        return Carrier.STUB
    return None


def carriers(
    far_ends: Collection[Pair],
    pieces: Sequence[Sequence[PinRef]],
    refs: Iterable[Ref],
    stands: tuple[Collection[PinRef], Iterable[Marker], Mapping[str, int]],
    mates: Collection[Pair] = (),
) -> tuple[tuple[PinRef, PinRef, Carrier], ...]:
    """How each directed conductor end is carried at its near pin; an uncarried end is left out (`stands`: stood pins, markers, page of each symbol).

    WIRE: one piece holds both pins. ARROW: pieces and pair references join them, on any page.
    STUB: an anchor, lane, join or copy marker stands in the near piece, or a marker on its page names the far pin (a bundle lane: and back, R3541).
    """
    stood, markers, page_of = stands
    markers = tuple(markers)
    wired = _joined(pieces)
    reffed = _joined([*pieces, *_placed_ends(refs, markers)])
    home = [(m, p) for m in markers for p in (m.end, *m.also) if m.page == page_of.get(p.sym)]
    carried = {wired.find(key(p)) for p in stood} | {wired.find(key(p)) for m, p in home if m.kind is RefKind.COPY}
    named = {(wired.find(key(m.end)), far) for m, p in home if p == m.end for far in m.far}
    lanes = {(wired.find(key(p)), far) for m, p in home if p != m.end for far in m.far}
    stub = (carried, named, lanes)
    carriers_ = ((near, far, _carrier(near, far, (wired, reffed), stub, mates)) for near, far in far_ends)
    return tuple((near, far, how) for near, far, how in carriers_ if how is not None)


def account_findings(
    far_ends: Collection[Pair],
    pieces: Sequence[Sequence[PinRef]],
    stood: Collection[PinRef],
    markers: Sequence[Marker],
    refs_nets: tuple[Iterable[Ref], Mapping[PinRef, str], Mapping[str, int], Collection[Pair]],
) -> tuple[Finding, ...]:
    """A finding per directed end that `carriers` leaves out, or that is a wire and a stub, or two stubs.

    `refs_nets` is the pair references, each pin's net, each symbol's page and the mate pairs.
    """
    refs, net_of, page_of, mates = refs_nets
    how = {(n, f): c for n, f, c in carriers(far_ends, pieces, refs, (stood, markers, page_of), mates)}
    named = Counter((p, far) for m in markers for p in (m.end, *m.also) for far in m.far)
    out = []
    for near, far in far_ends:
        carrier = how.get((near, far))
        if carrier is None:
            state = "not accounted: no wire and no reference stands for it"
        elif named[near, far] > (carrier is not Carrier.WIRE):
            state = "accounted twice: drawn as a wire and named by a reference" if carrier is Carrier.WIRE else "accounted twice: by two references"
        else:
            continue
        net = net_of.get(near, "")
        text = f"conductor {near.sym}.{near.pin} to {far.sym}.{far.pin} of net {net} {state}"
        out.append(Finding("CONNECTION_NOT_ACCOUNTED", text, page_of.get(near.sym), f"{near.sym},{net}"))
    return tuple(out)


def _pieces(cut: CutResult, placement: Placements, rnd: Round, problem: PlacementProblem) -> tuple[list[tuple[PinRef, ...]], set[PinRef]]:
    """The pins each drawn piece joins (a symbol's tied ports first) and the pins an anchor, fan lane or join stands at."""
    where = _where(placement)
    return [*tied(problem.symbols), *(pc for pr in rnd.routes.pages for pc in pr.pieces)], set(standing(problem, cut.flow, where, ()))


def _where(placement: Placements) -> dict[str, int]:
    return {p.sym: pg.page for pg in placement.pages for p in pg.placed}


def unaccounted(cut: CutResult, placement: Placements, rnd: Round, problem: PlacementProblem) -> tuple[Finding, ...]:
    """CORE-ACCOUNT over the finished layout: the pieces the last round's wires make, and the markers it placed."""
    where = _where(placement)
    pieces, stood = _pieces(cut, placement, rnd, problem)
    return account_findings(
        problem.facts.far_ends,
        pieces,
        stood,
        rnd.markers,
        (rnd.planned, {p: n.id for n in problem.nets for p in n.pins}, where, mate_ends(problem)),
    )


def end_carriers(cut: CutResult, placement: Placements, rnd: Round, problem: PlacementProblem) -> tuple[tuple[PinRef, PinRef, Carrier], ...]:
    """`carriers` over the finished layout: the value `CoreLayout.carriers` holds."""
    pieces, stood = _pieces(cut, placement, rnd, problem)
    return carriers(problem.facts.far_ends, pieces, rnd.planned, (stood, rnd.markers, _where(placement)), mate_ends(problem))
