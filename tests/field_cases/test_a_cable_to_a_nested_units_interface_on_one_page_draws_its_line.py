"""Field case: a cable between a cabinet header and a nested board unit's interface connector, drawn on one page.
The bug: the end at `-X7` had no pins on the page, so the line ran out to an off-page stub that named `-U1-X7`, a box on the same page.
Fixed by layout-0206, under layout-0155 (HL18) the harness line runs to a far end on this page; an arrow box prints its page and cell."""

from typing import TYPE_CHECKING

from _drawn_extent import Rect, body_g
from _drawn_pages import drawn_pages
from _factory import folded
from board_cab import build_board_cab
lazy import fransys as fr

from electrical_symbols import MARKER_TURNED, marker_symbol

if TYPE_CHECKING:
    from fransys_layout.drawing import Drawing, DrawnSymbol, DrawnWire


@folded
def _built() -> fr.BuildResult:
    return build_board_cab()


def _pages() -> list[Drawing]:
    return list(drawn_pages(_built().model).values())


def _stub_markers() -> list[DrawnSymbol]:
    """The reference markers that stand for the cable `-W1` (a stub to its far end)."""
    return [s for d in _pages() for s in d.symbols if s.key in {marker_symbol("stub"), MARKER_TURNED} and any("-W1" in v for _, v in s.slots)]


def _boxes(d: Drawing) -> list[Rect]:
    """The bodies of the interface connector `-U1-X7` on page `d`, found by its tag texts."""
    tags = {t.text.split(":")[0] for t in d.texts if t.text.startswith("-C1-U1-X7")}
    return [body_g(s) for s in d.symbols if s.key.startswith("connector") and tags]


def test_the_cabinet_page_wires_w1_to_the_replica_and_the_board_page_keeps_two_stubs() -> None:
    (cabinet,) = [d for d in _pages() if any(t.text.startswith("-U1-X7") for t in d.texts)]
    stubs = _stub_markers()
    assert stubs, "the check would pass over nothing"
    assert [m for m in stubs if m in cabinet.symbols] == []
    assert sorted(v.split()[-1] for m in stubs for _, v in m.slots) == ["-C1-X1:1", "-C1-X1:2"]
    assert {m.net for m in stubs} <= {w.net for w in cabinet.wires}


def test_the_line_reaches_the_interface_box() -> None:
    touched = [
        (b, w)
        for d in _pages()
        for b in _boxes(d)
        for w in d.wires
        if w.style == "trunk" and any(b[0] <= x <= b[2] and b[1] <= y <= b[3] for x, y in w.points)
    ]
    assert touched != []


def test_no_stub_end_names_a_box_standing_on_its_own_page() -> None:
    """A marker names the far end's box, which stands in the other drawing set: none names a box of its own page."""
    own = [
        m.slots
        for d in _pages()
        for m in _stub_markers()
        if m in d.symbols and any(t.text.startswith(v.split()[-1] + ":") for t in d.texts for _, v in m.slots)
    ]
    assert own == []


def _route() -> tuple[Rect, DrawnWire, Rect]:
    """`-U1-X7`'s box, `-W1`'s line on its page and `-X1`'s box beyond (the route's far end)."""
    for d in _pages():
        line = next((w for w in d.wires if w.style == "trunk"), None)
        if line is not None:
            boxes = sorted(_boxes(d), key=lambda b: b[1])
            return boxes[0], line, boxes[-1]
    msg = "no harness line is drawn"
    raise AssertionError(msg)


def test_the_line_ends_on_the_box_edge_facing_its_route_and_never_wraps_round_the_box() -> None:
    """The far box lies below, so the line ends on the bottom edge and stays below the box."""
    box, line, other = _route()
    assert other[1] > box[3]
    ends = [line.points[0], line.points[-1]]
    on_edge = [p for p in ends if p[1] == box[3] and box[0] <= p[0] <= box[2]]
    assert len(on_edge) == 1
    assert all(p[1] >= box[3] for p in line.points)


# TEXT_HIDES_TEXT: a falling stock of this file's builds, KI-1133 (R2647, TEXT-WIRE P0).
