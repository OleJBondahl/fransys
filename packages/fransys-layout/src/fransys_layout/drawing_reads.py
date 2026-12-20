"""Pure reads of a `Drawing`: counts a reader's eye would make, in G (R218).

Each takes the drawn values and returns an int, a tuple or a list of pairs. Crossing and bend counts read orthogonal
segments only; `struck_texts` reads any segment. The parameters are the drawing's own values from `fransys_layout.drawing`.
"""

from dataclasses import dataclass
from itertools import pairwise
from typing import TYPE_CHECKING
lazy from collections.abc import Sequence

lazy from .core.clearance import through_interior
lazy from .core.geometry import overlaps
lazy from .core.values import XY, Box

if TYPE_CHECKING:
    from .drawing import Drawing, DrawnText, DrawnWire

__all__ = (
    "SlotText",
    "fill_percent",
    "needless_bends",
    "page_texts",
    "struck_texts",
    "text_overlaps",
    "wire_bends",
    "wire_crossings",
    "wire_length",
)


def _segments(points: Sequence[XY]) -> list[tuple[XY, XY]]:
    return [(a, b) for a, b in pairwise(points) if a != b]


def _crosses(one: tuple[XY, XY], other: tuple[XY, XY]) -> bool:
    (ax, ay), (bx, by) = one
    (cx, cy), (dx, dy) = other
    if ay == by and cx == dx:
        return min(ax, bx) < cx < max(ax, bx) and min(cy, dy) < ay < max(cy, dy)
    if ax == bx and cy == dy:
        return min(ay, by) < cy < max(ay, by) and min(cx, dx) < ax < max(cx, dx)
    return False


def wire_crossings(wires: Sequence[DrawnWire]) -> int:
    """Pairs of segments of two different wires that cross strictly inside both (one each way)."""
    found = 0
    for i, first in enumerate(wires):
        for second in wires[i + 1 :]:
            if first.id == second.id:
                continue
            for one in _segments(first.points):
                found += sum(_crosses(one, other) for other in _segments(second.points))
    return found


def _turns(a: XY, b: XY, c: XY) -> bool:
    before = (b[0] - a[0], b[1] - a[1])
    after = (c[0] - b[0], c[1] - b[1])
    cross = before[0] * after[1] - before[1] * after[0]
    return cross != 0 or before[0] * after[0] + before[1] * after[1] < 0


def wire_bends(wires: Sequence[DrawnWire]) -> int:
    """Interior vertices where the direction changes; a straight continuation is no bend."""
    found = 0
    for wire in wires:
        segs = _segments(wire.points)
        found += sum(_turns(a, b, c) for (a, b), (_, c) in pairwise(segs))
    return found


def needless_bends(points: Sequence[XY]) -> int:
    """Bends beyond the fewest the end directions need: 0 same line and sense, 1 perpendicular, else 2 (points hold no pin facing)."""
    segs = _segments(points)
    if not segs[1:]:
        return 0
    ((ax, ay), (bx, by)), ((cx, cy), (dx, dy)) = segs[0], segs[-1]
    first, last = (bx - ax, by - ay), (dx - cx, dy - cy)
    cross, dot = first[0] * last[1] - first[1] * last[0], first[0] * last[0] + first[1] * last[1]
    fewest = 0 if cross == 0 and dot > 0 and first[0] * (dy - ay) == first[1] * (dx - ax) else 1 if dot == 0 else 2
    return max(0, sum(_turns(a, b, c) for (a, b), (_, c) in pairwise(segs)) - fewest)


def wire_length(wires: Sequence[DrawnWire]) -> int:
    """The summed length of all segments in G (abs dx plus abs dy)."""
    return sum(abs(b[0] - a[0]) + abs(b[1] - a[1]) for w in wires for a, b in _segments(w.points))


def text_overlaps(texts: Sequence[DrawnText | SlotText]) -> list[tuple[DrawnText | SlotText, DrawnText | SlotText]]:
    """The pairs of texts whose boxes overlap with positive area, each once; touching edges do not."""
    return [(a, b) for i, a in enumerate(texts) for b in texts[i + 1 :] if overlaps(a.box, b.box)]


def struck_texts(wires: Sequence[DrawnWire], texts: Sequence[DrawnText | SlotText]) -> list[tuple[DrawnWire, DrawnText | SlotText]]:
    """Each text with the first wire that passes through its interior, orthogonal or not; an edge run is clear (`through_interior`, layout-0472)."""
    first = [(next((w for w in wires if any(through_interior(a, b, t.box) for a, b in _segments(w.points))), None), t) for t in texts]
    return [(w, t) for w, t in first if w is not None]


@dataclass(frozen=True, slots=True)
class SlotText:
    """A string drawn in a symbol's slot: the box symdef measured from it, the id of its symbol and the string."""

    box: Box
    owner: str
    text: str
    kind: str = "SLOT"


def page_texts(drawing: Drawing) -> tuple[DrawnText | SlotText, ...]:
    """Every text a drawing carries: its texts, then each outline label, then each string in a symbol's slot (TEXT-BOX-MEASURED)."""
    slots = tuple(SlotText(box, s.id, dict(s.slots)[slot]) for s in drawing.symbols for slot, box in s.slot_ink)
    return drawing.texts + tuple(o.label for o in drawing.outlines if o.label is not None) + slots


def _ink(drawing: Drawing) -> list[tuple[int, int, int, int]]:
    """The (x0, y0, x1, y1) of every placed body, text, wire and outline of a drawing."""
    boxes = [s.outline for s in drawing.symbols if s.outline is not None]
    boxes += [t.box for t in page_texts(drawing)]
    found = [(b.x, b.y, b.x + b.w, b.y + b.h) for b in boxes]
    for points in [w.points for w in drawing.wires] + [o.points for o in drawing.outlines]:
        if points:
            xs, ys = [p[0] for p in points], [p[1] for p in points]
            found.append((min(xs), min(ys), max(xs), max(ys)))
    return found


def fill_percent(drawing: Drawing) -> int:
    """The share of the page's content box (`area`) that its placed ink spans, 0 to 100.

    The ink is one extent: the box around every symbol body, text, wire and outline, clipped to
    the area. A page with no ink, or no area, reads 0. Whole percent, rounded down.
    """
    ink = _ink(drawing)
    width, height = drawing.area.w, drawing.area.h
    if not ink or width <= 0 or height <= 0:
        return 0
    x0, y0 = max(0, min(i[0] for i in ink)), max(0, min(i[1] for i in ink))
    x1, y1 = min(width, max(i[2] for i in ink)), min(height, max(i[3] for i in ink))
    return max(0, x1 - x0) * max(0, y1 - y0) * 100 // (width * height)
