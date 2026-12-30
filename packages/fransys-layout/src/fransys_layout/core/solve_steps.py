"""The steps `solve` chains that are not one stage call: marks, flag sides, text and score (layout-0296)."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from .anchors import Stood, anchor_leads, anchor_pages, page_keeps
from .clearance import Keep, KeepKind, Own, room
from .geometry import inside, marker_box
from .outputs import Annotations, CoreLayout, scene
from .score import score
from .score_wiring import bundles

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from .flow_values import FlowGraph
    from .outputs import Marker, Placements
    from .values import Options, PlacementProblem, Size

_BESIDE_A_FLAG = (KeepKind.ANCHOR, KeepKind.KEEPOUT, KeepKind.BODY, KeepKind.TEXT, KeepKind.WIRE)


def annotate(placement: Placements, markers: tuple[Marker, ...], problem: PlacementProblem, options: Options) -> Annotations:
    """The frames, the markers and the anchors; the annexes are the router's, placed before its A* round (LABEL-LADDER)."""
    anchored, _ = anchor_pages(placement, problem, options)
    return Annotations(markers=markers, anchored=anchored, outlines=placement.outlines)


def _met(marker: Marker, keeps: Sequence[Keep], options: Options) -> bool:
    """True when the drawn box of `marker` holds or touches a wire of `keeps`, or lies on another of them; a wire at its tip is its own."""
    box = marker_box(marker, options, drawn=True)
    wires = [k for k in keeps if k.kind is KeepKind.WIRE]
    return bool(room(box, wires, own=Own(end=(marker.x, marker.y))) or room(box, [k for k in keeps if k.kind is not KeepKind.WIRE], "open"))


def sided(markers: Sequence[Marker], keeps: Mapping[int, Sequence[Keep]], options: Options, area: Size) -> tuple[Marker, ...]:
    """Each turned flag mirrored where a foreign wire, text, body or marker meets its fixed side and nothing meets the mirror on the page.

    `keeps` are each page's boxes, its markers apart. Flags are taken in the markers' order, each against the boxes already decided, so two
    never turn into each other (R7458).
    """
    out = list(markers)
    for i, m in enumerate(out):
        if (turn := options.marker_mirrors.get(m.orient)) is None:
            continue
        others = (o for j, o in enumerate(out) if j != i and o.page == m.page)
        boxes = (Keep("", marker_box(o, options, drawn=True), KeepKind.MARKER, o.end.sym) for o in others)
        own = {m.net, *(net for net, _ in m.leads)}
        foreign = [
            k
            for k in (*keeps.get(m.page, ()), *boxes)
            if not (k.kind is KeepKind.WIRE and k.net in own) and not (k.kind is KeepKind.KEEPOUT and k.owner == m.end.sym)
        ]
        other = replace(m, orient=turn)
        if _met(m, foreign, options) and not _met(other, foreign, options) and inside(marker_box(other, options, drawn=True), area, edge="closed"):
            out[i] = other
    return tuple(out)


def flags_sided(layout: CoreLayout, problem: PlacementProblem, options: Options) -> CoreLayout:
    """`layout` with its turned flags sided against what stands on their pages, the routed wires and their labels among it."""
    notes = layout.annotations
    drawn = (*(w for r in layout.routes.pages for w in r.wires), *anchor_leads(notes.anchored))
    keeps = {}
    for pg in layout.placement.pages:
        labels = [a for a in notes.annexes if a.page == pg.page]
        stood = Stood(anchored=notes.anchored, wires=[w for w in drawn if w.page == pg.page], labels=labels)
        texts = (Keep("", t, KeepKind.TEXT, p.sym) for p in pg.placed for t in p.texts)
        keeps[pg.page] = (*page_keeps(pg, stood, problem, options, _BESIDE_A_FLAG), *texts)
    return replace(layout, annotations=replace(notes, markers=sided(notes.markers, keeps, options, layout.area)))


def scored(layout: CoreLayout, problem: PlacementProblem, flow: FlowGraph) -> CoreLayout:
    """The layout with its score; the flow is the re-cut's, so the fans are the final ones."""
    return replace(layout, score=score(scene(layout, problem, flow), bundles(flow.fans)))
