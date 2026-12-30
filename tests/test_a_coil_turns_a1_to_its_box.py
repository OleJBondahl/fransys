"""Layout-0181: a coil wired to a box turns its A1 pin to the box, so no wire turns back.

The unit wires each relay's coil pins to the root's connector pins (`-K1:A1` to `-X1:1`,
`-K2:A1` to `-X2:1`, and the A2 pins to the pins 2). Only each pin's off stub is a reference.
"""

import fransys as fr
import fransys_parts
from _drawn_pages import drawn_pages, markers_in, ref_texts
from _factory import folded
from _model_build_cover import printed
from fransys_author.design import Design

from fransys_model.layout import DrawingSet, Page, layout_of


@folded
def _k1():
    """A unit whose root `DEMO-IO-2X` wires each pin to a relay's coil, two pins to the parent."""
    parts = fransys_parts.load("demo_parts")
    d = Design(parts)
    d.project(title="Turned", number="P-1", customer="Example Co", revision=1, author="OJB")
    d.revision(1, date="2026-09-25", text="First issue", created="XX")
    p1 = d.item("DEMO-CONN-2P", designation="P1", group=d.group("T", "Top"), at=d.location("TOP", "Top"))
    u = d.scope("u").unit("dev", revision=1, interface="1")
    u.revision(1, date="2026-01-01", text="First release", created="XX")
    g = u.group("G", "Group")
    root = u.item("DEMO-IO-2X", designation="U2", group=g, name="root")
    ka = u.item("DEMO-RLY-2CO-24", designation="K1", parent=root, group=g, name="ka")
    kb = u.item("DEMO-RLY-2CO-24", designation="K2", parent=root, group=g, name="kb")
    wire = u.wiring(colour="BU", cross_section="0.5")
    wire(root.fn("x1")[1], ka.fn("coil").A1)
    wire(root.fn("x1")[2], ka.fn("coil").A2)
    wire(root.fn("x2")[1], kb.fn("coil").A1)
    wire(root.fn("x2")[2], kb.fn("coil").A2)
    top = d.wiring(colour="BU", cross_section="0.5")
    top(root.fn("x1")[1], p1[1])
    top(root.fn("x2")[1], p1[2])
    u.boundary(root.fn("x1"))
    u.boundary(root.fn("x2"))
    return fr.build(parts, *printed(d.draft()))


def _own_drawings(model, *, own: bool):
    """The Drawings of the pages of the unit's own sets (`own`), or of the top-level sets."""
    sets = {s.id for s in layout_of(model, DrawingSet).values() if (s.unit is not None) == own}
    pages = {p.id for p in layout_of(model, Page).values() if p.drawing_set in sets}
    return [d for page, d in drawn_pages(model).items() if page in pages]


def _markers(model, *, own: bool):
    """Every reference marker on a page of the unit's own sets (`own`), or of the top-level sets."""
    return [m for d in _own_drawings(model, own=own) for m in markers_in(d)]


def test_the_coils_turn_a1_to_the_box_and_only_the_off_stubs_are_references() -> None:
    """Both coils stand R180 and each A1 wire is one straight drop; no A1 end is a reference."""
    model = _k1().model
    drawings = _own_drawings(model, own=True)
    assert [s.orient for d in drawings for s in d.symbols if s.key == "operating-device"] == ["R180", "R180"]
    found = _markers(model, own=True)
    assert len(found) == 2
    assert all(ref_texts(m)[0].startswith("\N{LEFTWARDS ARROW}") for m in found)
    drops = [w for d in drawings for w in d.wires if len(w.points) == 2 and w.points[0][0] == w.points[1][0]]
    assert len(drops) == 2
