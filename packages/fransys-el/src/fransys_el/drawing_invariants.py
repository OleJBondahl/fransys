"""The invariants of a finished `Drawing`: no two things overlap, nothing leaves the page.

`OVERLAP`: two symbol bodies, a text and a body, a wire through a text, or a wire
across a body meet with positive area. `TEXT_HIDES_TEXT`: two things that each carry reader text (a marker, a text,
a slot string) meet. `OUT_OF_PAGE`: a body, a text or a wire vertex lies outside
the content box or touches its edge (R746). `WIRE_OVER_REFERENCE`: a wire or a dot meets a reference marker's box.
`WIRE_NOT_ORTHOGONAL`: a wire has a diagonal segment. A unit frame is not
a body and a text is not part of an outline. Pure: reads `Drawing` values only. One finding per
member (a body pair, a wire and what it meets, a text).
"""

from itertools import combinations
from typing import TYPE_CHECKING

from fransys_layout.core import Box, inside, overlaps
from fransys_layout.drawing import page_texts, struck_texts, text_overlaps
from fransys_layout.symbols import line_pitch
lazy from fransys_model.kernel import Finding

from .drawn_geometry import crooked, dot_on_marker, dot_on_pin, over_markers, stray, through_bodies, wire_name
from .drawn_netlist import is_marker
from .drawn_places import Spot, finding_at
from .write_tables import line_count

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence

    from electrical_symbols import Library
    from fransys_layout.drawing import Drawing, DrawnSymbol, DrawnText, SlotText
    from fransys_model.kernel import Id
    from fransys_model.layout import Page

    from .drawn_netlist import Netlist, PagePart
    from .drawn_places import Places

__all__ = ["drawing_invariant_findings"]

XY = tuple[int, int]


def _at(box: Box) -> str:
    return f"({box.x}, {box.y})"


def _text_name(t: DrawnText | SlotText, box: Box) -> str:
    """A text as a member names it: its string, its kind and owner where it has them, and its position."""
    held = ", ".join(x for x in (t.kind, f"owner {t.owner}" if t.owner else "") if x)
    return f'text "{t.text}"{f" ({held})" if held else ""} at {_at(box)}'


def _mark(symbol: DrawnSymbol) -> str | None:
    """The side a symbol speaks for in a text pair: a marker's id, else none (a body carries no reader text)."""
    return symbol.id if is_marker(symbol) else None


def _side(text: DrawnText | SlotText) -> object:
    """The side a text speaks for: a slot string folds into its symbol, so a marker's slot ink is the marker."""
    return text.owner if text.kind == "SLOT" else id(text)


def _meets(drawing: Drawing, ports: Mapping[str, XY], texts: Sequence[DrawnText | SlotText]) -> Iterator[tuple[str, object, object]]:
    """(member, side, side) of each two things that meet; a side is None where the thing carries no reader text.

    A dot on a marker is `over_markers`'s; a dot on its symbol's own pin point is a connection.
    """
    held = [s for s in drawing.symbols if s.outline is not None]
    markers = {s.id: s for s in held if is_marker(s)}
    for a, b in combinations(held, 2):
        if a.outline and b.outline and overlaps(a.outline, b.outline) and not dot_on_marker(a, b) and not dot_on_pin(a, b, ports):
            yield f"{a.key} / {b.key}", _mark(a), _mark(b)
    for t in texts:
        b = t.box  # a tag meets a marker box it shares an edge with: the stroke covers its letters (R7161)
        edged = (Box(b.x - 1, b.y, b.w + 2, b.h), Box(b.x, b.y - 1, b.w, b.h + 2)) if t.kind == "TAG" else (b,)
        for s in held:
            if s.outline and any(overlaps(x, s.outline) for x in (edged if is_marker(s) else (b,))) and not _own_slot(t, s, markers):
                yield f"{_text_name(t, t.box)} / {s.key} at {_at(s.outline)}", _side(t), _mark(s)
    for a, b in text_overlaps(texts):
        yield f"{_text_name(a, a.box)} / {_text_name(b, b.box)}", _side(a), _side(b)
    for w, t in struck_texts(drawing.wires, [t for t in texts if not (t.kind == "SLOT" and t.owner in markers)]):
        yield f"{wire_name(w)} / {_text_name(t, t.box)}", None, _side(t)


def _own_slot(t: DrawnText | SlotText, s: DrawnSymbol, markers: Mapping[str, DrawnSymbol]) -> bool:
    """A symbol's slot meets its own box; a dot on a marker is `over_markers`'s, under the marker's words too."""
    under = markers.get(t.owner or "")
    return t.kind == "SLOT" and (t.owner == s.id or (under is not None and dot_on_marker(s, under)))


# KI-1142: the stock of corpus:legacy_shape and example:board_cab, which no test file anchors (R2647, R2667).
def page_overlaps(drawing: Drawing, ports: Mapping[str, XY] | None = None) -> tuple[list[str], list[str]]:
    """What meets what on one page: the OVERLAP members, then the TEXT_HIDES_TEXT members, one per pair of reader-text sides.

    Two slots of one symbol are two reader texts: their meeting is a TEXT_HIDES_TEXT member of its own (R2667).
    """
    found = [(m, None in (a, b), frozenset((a, b)) if a != b else m) for m, a, b in _meets(drawing, ports or {}, page_texts(drawing))]
    return [m for m, solo, _ in found if solo], list({pair: m for m, solo, pair in found if not solo}.values())


def outside(drawing: Drawing) -> list[str]:
    """What lies outside the content box of one page: bodies, then texts."""
    found = [s.key for s in drawing.symbols if s.outline and not inside(s.outline, drawing.area)]
    texts = [f"text at {_at(t.box)}" for t in page_texts(drawing) if not inside(t.box, drawing.area)]
    return found + texts


def _off_stack(t: DrawnText, stacked: Sequence[DrawnText], library: Library) -> bool:
    """A where-text with no last line of a text of its owner's stack within one `line_pitch` before it (WHERE-TEXT-PITCH)."""
    start = t.box.x if t.turned else t.box.y
    pitch = line_pitch(library, t.box.w if t.turned else t.box.h)
    gaps = [start - (p.box.x if p.turned else p.box.y) - pitch * (line_count(p.text) - 1) for p in stacked if p.owner == t.owner and p is not t]
    return t.kind == "WHERE" and not any(0 < g <= pitch for g in gaps)


def _stacked(texts: Sequence[DrawnText]) -> list[DrawnText]:
    return [t for t in texts if t.kind in {"TAG", "WHERE"}]


def where_far(drawing: Drawing, library: Library) -> list[str]:
    """The where-texts that stand off their stack: none within one `line_pitch` of the line before it.

    `write_tables.line_box` stacks a line one `line_pitch` below the last line before it, at the text height, the box's own extent.
    """
    stacked = _stacked(drawing.texts)
    return [f"text at {_at(t.box)}" for t in stacked if _off_stack(t, stacked, library)]


def _findings(places: Places, code: str, page: Id[Page], members: list[str]) -> list[Finding]:
    """One finding per member, so a finding count is a member count; the message names the member."""
    return [finding_at(places, code, page, member) for member in members]


def _page_findings(places: Places, page: Id[Page], part: PagePart, net: Netlist) -> list[Finding]:
    drawing, library = part.drawing, net.library
    box = Box(0, 0, drawing.area.w, drawing.area.h)
    over, hides = page_overlaps(drawing, part.ports)
    marked = over_markers(part, lambda point: net.union.find((page, point)))
    out = [*outside(drawing), *stray(part, box)]
    far = where_far(drawing, library)
    return [
        *_findings(places, "OVERLAP", page, [*over, *through_bodies(part)]),
        *_findings(places, "TEXT_HIDES_TEXT", page, hides),
        *_findings(places, "WIRE_OVER_REFERENCE", page, marked),
        *_findings(places, "OUT_OF_PAGE", page, out),
        *(finding_at(places, "WIRE_NOT_ORTHOGONAL", page, f"wire at {w.points[0]}", Spot(w.net, w.points[0])) for w in crooked(part)),
        *_findings(places, "WHERE_TEXT_FAR", page, far),
    ]


def drawing_invariant_findings(net: Netlist, places: Places) -> tuple[Finding, ...]:
    """The invariant codes for each page of `net` that has any."""
    return tuple(f for page, part in net.pages.items() for f in _page_findings(places, page, part, net))
