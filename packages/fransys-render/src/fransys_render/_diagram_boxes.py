"""The boxes and tabs of a diagram sheet: drawn from the placed values, texts from derive."""

from typing import TYPE_CHECKING

from fransys_layout import Direction

if TYPE_CHECKING:
    from collections.abc import Iterable

    from fransys_layout import DiagramBox, DiagramLayout, DiagramLine, DiagramTab

    from ._cable_pen import Pen


def tab_outer(edge: int, tab: DiagramTab, lines: Iterable[DiagramLine]) -> int | None:
    """Where the tab's own cable touches it: the nearest line point at the tab's `y` past `edge`."""
    east = tab.side is Direction.E
    xs = [p.x for line in lines if line.cable == tab.cable for p in line.points if p.y == tab.y and (p.x > edge if east else p.x < edge)]
    if not xs:
        return None
    return min(xs) if east else max(xs)


def _tab(pen: Pen, box: DiagramBox, tab: DiagramTab, lines: Iterable[DiagramLine], tab_pad: int) -> str:
    """One tab: a rectangle on the box edge reaching to its line, the text a pad inside."""
    east = tab.side is Direction.E
    edge = box.x + box.width if east else box.x
    outer = tab_outer(edge, tab, lines)
    if outer is None:
        reach = tab.text_width + 2 * tab_pad
        outer = edge + reach if east else edge - reach
    left = min(edge, outer)
    height = pen.font_g + 2 * tab_pad
    rect = pen.rect("diagram-tab", (left, tab.y - height // 2, abs(outer - edge), height), dashed=False)
    if not tab.text:
        return rect
    return rect + pen.text("tab", (left + tab_pad, tab.y - pen.font_g // 2), tab.text)


def box_parts(pen: Pen, box: DiagramBox, lines: tuple[DiagramLine, ...], diagrams: DiagramLayout) -> str:
    """A box's outline, its texts and its tabs."""
    line_step = pen.font_g + diagrams.text_lead
    shape = (box.x, box.y, box.width, box.height)
    parts = [pen.rect("diagram-box", shape, dashed=False)]
    for k, text in enumerate(box.texts):
        at = (box.x + diagrams.text_pad, box.y + diagrams.text_pad + k * line_step)
        parts.append(pen.text("box", at, text))
    parts.extend(_tab(pen, box, tab, lines, diagrams.tab_pad) for tab in box.tabs)
    return "".join(parts)
