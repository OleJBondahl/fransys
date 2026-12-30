"""The diagram engine's lint feed: a placed sheet to the scene `lint_diagram` checks."""

from fransys_layout.core.values import Box
from fransys_layout.engines.overview.lanes.labels import label_box
from fransys_layout.engines.overview.sizes import (
    TAB_PAD,
    TEXT_LEAD,
    TEXT_PAD,
    tab_rect,
)
from fransys_layout.lint._diagram_scene import Scene, SceneBox, SceneLine, SceneText, shapes
lazy from fransys_layout.engines.overview.sheet_values import (
    DiagramBox,
    DiagramFacts,
    DiagramLine,
    PlacedSheet,
)
lazy from fransys_layout.geometry import Point


def _scene_box(box: DiagramBox, text_height: int) -> SceneBox:
    rect = Box(x=box.x, y=box.y, w=box.width, h=box.height)
    return SceneBox(box=box.box, rect=rect, tabs=tuple(tab_rect(box, t, text_height) for t in box.tabs))


def _box_texts(box: DiagramBox, widths: tuple[int, ...], text_height: int) -> list[SceneText]:
    pitch = text_height + TEXT_LEAD
    return [
        SceneText(
            owner=box.box,
            rect=Box(x=box.x + TEXT_PAD, y=box.y + TEXT_PAD + k * pitch, w=w, h=text_height),
        )
        for k, w in enumerate(widths)
    ]


def _tab_texts(box: DiagramBox, text_height: int) -> list[SceneText]:
    texts = []
    for tab in box.tabs:
        rect = tab_rect(box, tab, text_height)
        inner = Box(x=rect.x + TAB_PAD, y=rect.y, w=tab.text_width, h=rect.h)
        texts.append(SceneText(owner=tab.cable, rect=inner))
    return texts


def _label_text(line: DiagramLine, facts: DiagramFacts) -> SceneText:
    width = next(ln.label_width for ln in facts.lines if (ln.cable, ln.a, ln.b) == (line.cable, line.a, line.b))
    rect = label_box(line.text_x, line.text_y, width, facts.text_height)
    return SceneText(owner=line.cable, rect=rect)


def _touches(point: Point, box: SceneBox) -> bool:
    return any(s.x <= point.x <= s.x + s.w and s.y <= point.y <= s.y + s.h for s in shapes(box))


def _scene_line(line: DiagramLine, boxes: tuple[SceneBox, ...], markers: tuple[Point, ...]) -> SceneLine:
    """The line with `start` the end box (`a` or `b`) its first point touches, `stop` the other."""
    first = next((box for box in boxes if box.box == line.a and _touches(line.points[0], box)), None)
    start, other = (line.a, line.b) if first is not None else (line.b, line.a)
    stop = None if line.points[-1] in markers else other
    return SceneLine(cable=line.cable, a=line.a, b=line.b, start=start, stop=stop, points=line.points)


def scene_of(facts: DiagramFacts, sheet: PlacedSheet) -> Scene:
    """The lint scene of `sheet`: its boxes with tabs, every printed text, lines and markers."""
    widths = {b.box: b.text_widths for b in facts.boxes}
    th = facts.text_height
    markers = tuple(Point(x=m.x, y=m.y) for m in sheet.markers)
    boxes = tuple(_scene_box(b, th) for b in sheet.boxes)
    texts = [t for b in sheet.boxes for t in (*_box_texts(b, widths[b.box], th), *_tab_texts(b, th))]
    labels = tuple(_label_text(line, facts) for line in sheet.lines)
    texts += labels
    titles = tuple(SceneText(owner=t.owner, rect=Box(x=t.x, y=t.y, w=t.width, h=t.height)) for t in sheet.texts)
    texts += titles
    labels += titles  # a place frame's title is struck like a label
    lines = tuple(_scene_line(line, boxes, markers) for line in sheet.lines)
    return Scene(boxes=boxes, texts=tuple(texts), lines=lines, markers=markers, labels=labels)
