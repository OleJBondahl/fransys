"""The diagram placer: a reading's facts to its placed sheets, boxes, tabs, lines, markers."""

lazy from collections.abc import Sequence

from fransys_layout.core.values import Box
from fransys_layout.engines.overview.cutting import jump_stubs, stubs
from fransys_layout.engines.overview.lanes.diagram_frame import build_frame
from fransys_layout.engines.overview.lanes.diagram_route import Half, route
from fransys_layout.engines.overview.lanes.labels import label_lines
from fransys_layout.engines.overview.place_frames import sheet_frames
from fransys_layout.engines.overview.sheet_values import (
    DiagramBox,
    DiagramLine,
    DiagramTab,
    PlacedDiagram,
    PlacedMarker,
    PlacedSheet,
    PlacedText,
)
from fransys_layout.engines.overview.sizes import TEXT_LEAD, tab_text
from fransys_layout.geometry.adapter import Direction
lazy from fransys_layout.engines.overview.lanes.frame_values import Frame, FrameBox
lazy from fransys_layout.engines.overview.sheet_values import DiagramFacts, LineFacts, PlacedFrame


def _halves(frame: Frame, facts: DiagramFacts, i: int) -> tuple[Half, ...]:
    """The runs of line `i`, one per sheet, each from the box on it (a to b on a single sheet)."""
    first, second = frame.ends_of(i)
    if i in frame.jumps:
        return jump_stubs(first, second, facts.lines[i].label_width, facts.lines[i].marker_w)
    if first[0] != second[0]:
        cut = next(c for c in frame.cuts if i in c.lines)
        return stubs(first, second, cut, facts.lines[i].marker_w)
    points = route(frame, i, first, second)
    if first[1].box != facts.lines[i].a:
        points = points[::-1]
    return (Half(sheet=first[0], points=points, other=None),)


def _box(box: FrameBox, facts: DiagramFacts) -> DiagramBox:
    tabs = tuple(
        DiagramTab(cable=facts.lines[e.line].cable, side=e.side, y=e.y, text=tab_text(facts.lines[e.line], box.box), text_width=e.tab)
        for e in box.ends
        if e.tab is not None
    )
    return DiagramBox(
        box=box.box,
        dashed=box.dashed,
        texts=next(b.texts for b in facts.boxes if b.box == box.box),
        x=box.x,
        y=box.y,
        width=box.width,
        height=box.height,
        tabs=tabs,
    )


def _facing(half: Half) -> Direction:
    """The side a half's last run leaves toward: east when it ends going right, else west."""
    return Direction.E if half.points[-1].x > half.points[-2].x else Direction.W


def _keeps(frames: Sequence[PlacedFrame]) -> tuple[Box, ...]:
    """Each frame's four edges and its title, which no line label covers."""
    found: list[Box] = []
    for f in frames:
        found += [Box(f.x, f.y - 1, f.width, 2), Box(f.x, f.y + f.height - 1, f.width, 2)]
        found += [Box(f.x - 1, f.y, 2, f.height), Box(f.x + f.width - 1, f.y, 2, f.height)]
        found.append(Box(f.title_x, f.title_y, f.title_width, f.title_height))
    return tuple(found)


def _place_frames(facts: DiagramFacts, boxes: Sequence[DiagramBox], here: Sequence[tuple[LineFacts, Half]]) -> tuple[PlacedFrame, ...]:
    """The sheet's frames; a line that ends in a marker here leaves its frame."""
    whole = [DiagramLine(cable=ln.cable, a=ln.a, b=ln.b, label=ln.label, points=h.points, text_x=0, text_y=0) for ln, h in here if h.other is None]
    return sheet_frames(facts, boxes, whole)


def _sheet(number: int, frame: Frame, facts: DiagramFacts, halves: Sequence[tuple[Half, ...]]) -> PlacedSheet:
    """Sheet `number` with its boxes and the lines and markers of the halves lying on it."""
    boxes = tuple(_box(b, facts) for c in frame.sheets[number - 1].columns for b in c.boxes)
    here = [(facts.lines[i], h) for i, hs in enumerate(halves) for h in hs if h.sheet == number]
    frames = _place_frames(facts, boxes, here)
    lines = label_lines([(ln, h.points) for ln, h in here], boxes, facts.text_height, lead=TEXT_LEAD, keeps=_keeps(frames))
    markers = tuple(
        PlacedMarker(cable=ln.cable, a=ln.a, b=ln.b, at_sheet=h.other, x=h.points[-1].x, y=h.points[-1].y, facing=_facing(h))
        for ln, h in here
        if h.other is not None
    )
    texts = tuple(PlacedText(owner=f.frame, x=f.title_x, y=f.title_y, width=f.title_width, height=f.title_height) for f in frames)
    return PlacedSheet(number=number, boxes=boxes, lines=lines, markers=markers, texts=texts, frames=frames)


def place_diagram(facts: DiagramFacts) -> PlacedDiagram | None:
    """The placed diagram of `facts`, or None when it cannot be placed on its sheet."""
    frame = build_frame(facts)
    if frame is None:
        return None
    halves = [_halves(frame, facts, i) for i in range(len(facts.lines))]
    sheets = tuple(_sheet(s.number, frame, facts, halves) for s in frame.sheets)
    return PlacedDiagram(unit=facts.scope, sheets=sheets)
