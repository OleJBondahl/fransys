"""Stages 6 to 8a as one loop (E11, R1222): route, then stand each loss as a reference the next round routes round.

A round has one plan (R2618): its wires and its markers are laid from the same references. After every round each required
conductor end is drawn or named by a reference end (R2650); the loss set only grows, so the loop ends.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, NamedTuple

from .anchors import Stood, anchor_leads, anchor_pages, page_keeps
from .cut_loss import arrowed, restood, stated, whole, withdrawn
from .cut_pieces import tied
from .fallback import fallback
from .outputs import Demand, Placements, Refused, Routes
from .route import route_pages, seat_page
from .route_env import LostKey, Unlaid, lost_key
from .route_fixed import Laid, fixed_wires
from .text_markers import placed_marks

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from .annex_values import AnnexBox
    from .flow_values import CutResult
    from .outputs import Marker
    from .values import Finding, Options, PinRef, PlacementProblem, Ref


class Plan(NamedTuple):
    """One round's plan: the cut with the fallback references added, those references alone, and the conductors withheld."""

    cut: CutResult
    refs: tuple[Ref, ...]
    lost: frozenset[LostKey]
    apart: tuple[Refused, ...] = ()


class Round(NamedTuple):
    """What the loop leaves: the markers with their REFERENCE_UNPLACED findings and room demands.

    Also the routes, and the references of the lost conductors.
    """

    markers: tuple[Marker, ...]
    missed: tuple[Finding, ...]
    routes: Routes
    refs: tuple[Ref, ...]
    lost: tuple[Refused, ...] = ()
    asks: tuple[Demand, ...] = ()
    apart: tuple[Refused, ...] = ()
    legless: tuple[PinRef, ...] = ()
    planned: tuple[Ref, ...] = ()


def plan_of(cut: CutResult, placement: Placements, problem: PlacementProblem, lost: Mapping[LostKey, Refused]) -> Plan:
    """The carriers after `lost`: each loss whole, as a fallback reference beside the cut's joins; each planned end at a withheld pin asked again."""
    fans = (cut.flow.fans, tied(problem.symbols))
    named = stated(lost.values(), cut.flow.columns, problem.facts.far_ends)
    gone = withdrawn(named, problem.facts.far_ends, cut.spec.drawn, fans)
    groups, down = whole(named, problem.facts.far_ends, cut.spec.drawn, (gone, {p.sym for pg in placement.pages for p in pg.placed}), fans)
    apart = tuple(Refused(n, pair) for n, pair in cut.spec.unjoined)
    refs = fallback(cut, placement, (*groups, *apart))
    plan = arrowed(cut.spec.reference_plan, set(problem.facts.far_ends), down.keys())
    stood = restood(plan, down.keys(), groups, gone, cut.spec.drawn)
    lost_pins = {p for r in named for p in r.ends}
    withheld = frozenset(lost) | {lost_key(net, (pin,)) for pin, net in down.items() if pin not in lost_pins}
    withheld |= {Unlaid(lost_key(g.net, pair)) for g in groups for pair in gone if pair[0] in g.ends}  # a withdrawn conductor lays no wire
    return Plan(replace(cut, spec=replace(cut.spec, reference_plan=(*stood, *refs))), refs, withheld, apart)


def _paged(
    placement: Placements, problem: PlacementProblem, options: Options, laid: Laid
) -> tuple[list[tuple[Placements, Laid]], tuple[Finding, ...]]:
    """Each page alone with what stands on it before routing, and the anchors' findings."""
    anchored, found = anchor_pages(placement, problem, options)
    leads = anchor_leads(anchored)
    paged = [
        (
            Placements((page,), outlines=placement.outlines),
            laid._replace(keeps=page_keeps(page, Stood(laid.markers, anchored), problem, options), leads=leads),
        )
        for page in placement.pages
    ]
    return paged, found


def reseated(cut: CutResult, placement: Placements, problem: PlacementProblem, options: Options, last: Round) -> tuple[AnnexBox, ...]:
    """The labels of the `last` round, each one reading as another's moved; no round reads them back (LABEL-LADDER)."""
    paged, _ = _paged(placement, problem, options, Laid(markers=last.markers))
    return tuple(a for at, page in zip(paged, last.routes.pages, strict=True) for a in seat_page(at, cut, problem, options, page))


def routed(placement: Placements, cut: CutResult, problem: PlacementProblem, options: Options, laid: Laid) -> Routes:
    """Stage 6 once per page, each with that page's marker and anchor keeps as obstacles."""
    paged, found = _paged(placement, problem, options, laid)
    parts = [route_pages(one, cut, problem, options, its) for one, its in paged]
    return Routes(
        tuple(p for r in parts for p in r.pages),
        tuple(n for r in parts for n in r.failed),
        (*found, *(f for r in parts for f in r.findings)),
    )


def _stand(plan: Plan, placement: Placements, problem: PlacementProblem, options: Options, labels: Sequence[AnnexBox]) -> Round:
    """One round from one plan: fixed wires, every reference as a marker, then labels and A* round their boxes (E11).

    `labels` are what the round before stood: each keeps its spot unless this round's keeps take it, as a new loss's marker does.
    """
    wires = fixed_wires(placement, plan.cut, problem, options, lost=plan.lost)
    fixed = {pg: f._replace(labels=tuple(a for a in labels if a.page == pg)) for pg, f in wires.items()}
    markers, missed, asks, legless = placed_marks(plan.cut, placement, problem, options, fixed)
    routes = routed(placement, plan.cut, problem, options, Laid((), fixed, plan.lost, markers, ()))
    return Round(markers, missed, routes, plan.refs, (), asks, plan.apart, legless, plan.cut.spec.reference_plan)


def route_round(cut: CutResult, placement: Placements, problem: PlacementProblem, options: Options) -> Round:
    """Round k routes what no earlier round lost; round k's losses stand as references in round k+1.

    It stops after the first round that loses nothing (R1245), or at `route_fallback_rounds`, where a
    last stand lets the final round's losses become references (R1244, KI-1120).
    """
    lost: dict[LostKey, Refused] = {}
    labels: Sequence[AnnexBox] = ()
    left = options.route_fallback_rounds
    while True:
        rnd = _stand(plan_of(cut, placement, problem, lost), placement, problem, options, labels)._replace(lost=tuple(lost.values()))
        new = {k: r for r in rnd.routes.failed if (k := lost_key(r.net, r.ends)) not in lost}
        lost |= new
        labels = rnd.routes.labels
        if not new:
            return rnd
        if not left:
            return _stand(plan_of(cut, placement, problem, lost), placement, problem, options, labels)._replace(lost=tuple(lost.values()))
        left -= 1
