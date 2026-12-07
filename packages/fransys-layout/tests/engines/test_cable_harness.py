"""Harness blocks: a dashed box around the cable boxes.

Each test names its spec acceptance item and the probe that must make it fail. Models are
invented; nothing here names a real plant.
"""

from dataclasses import replace
from functools import partial
from itertools import pairwise
from types import SimpleNamespace
from typing import Any

from _factory import folded
from cable_checks import (
    assert_no_shared_stretch,
    assert_on_the_grid,
    assert_outside_the_box,
    block_of,
)
from cable_facts import block_facts
from cable_models import design
from cable_models import lay as _lay

from electrical_symbols import LIBRARY
from fransys_layout.engines.cable.place import _widest, block_pitch, place_block
from fransys_layout.engines.cable.read.facts import block_facts as block_facts_of
from fransys_layout.engines.cable.values import CableFacts, CoreFacts, EndFacts, PinFacts
from fransys_layout.geometry import WIRING_GRID, text_width_g
from fransys_layout.symbols import text_room_on
from fransys_model.derive.cable_drawing import block_cables, cable_heading
from fransys_model.kernel import make_id
from fransys_model.layout import sheet_format_of, tuning_of
from fransys_model.vocab import Conductor, Item, Port

G = WIRING_GRID
_CABLE, _MOTOR = "DEMO-CBL-4G1.5", "DEMO-MOTOR-4KW"
_PROJECT: dict[str, Any] = {
    "title": "Harness blocks",
    "number": "P-1011",
    "customer": "Example Co",
    "revision": 1,
    "author": "OJB",
}

_design = partial(design, _PROJECT)


@folded
def _fan_out() -> SimpleNamespace:
    """Harness: W1 (M1:U, V to M2:U, V, 5000 mm) and W2 (M1:W to M3:U) share end -M1."""
    parts, d = _design()
    c1, g = d.location("C1", "Cabinet"), d.group("G", "Group")
    harness = d.harness(designation="WH1", at=c1, group=g)
    m1, m2, m3 = (d.item(_MOTOR, designation=f"M{n}", parent=harness, at=c1, group=g) for n in (1, 2, 3))
    w1 = d.cable(_CABLE, designation="W1", parent=harness, at=c1, length_mm=5000)
    w1.core(1, m1["U"], m2["U"])
    w1.core(2, m1["V"], m2["V"])
    w2 = d.cable(_CABLE, designation="W2", parent=harness, at=c1)
    w2.core(1, m1["W"], m3["U"])
    frozen, layout = _lay(parts, d)
    return SimpleNamespace(frozen=frozen, layout=layout, harness=harness.id, m1=m1.id, w1=w1.id)


@folded
def _short() -> SimpleNamespace:
    """Harness: W1 (5000 mm) and W2, one core each, from -M1 to -M2 and -M3."""
    parts, d = _design()
    c1, g = d.location("C1", "Cabinet"), d.group("G", "Group")
    harness = d.harness(designation="WH6", at=c1, group=g)
    m1, m2, m3 = (d.item(_MOTOR, designation=f"M{n}", parent=harness, at=c1, group=g) for n in (1, 2, 3))
    w1 = d.cable(_CABLE, designation="W1", parent=harness, at=c1, length_mm=5000)
    w1.core(1, m1["U"], m2["U"])
    d.cable(_CABLE, designation="W2", parent=harness, at=c1).core(1, m1["V"], m3["U"])
    frozen, layout = _lay(parts, d)
    return SimpleNamespace(frozen=frozen, layout=layout, harness=harness.id, w1=w1.id)


@folded
def _shared_lone() -> SimpleNamespace:
    """A lone cable W1 whose cores 1 and 2 both land on -M1:U."""
    parts, d = _design()
    c1, g = d.location("C1", "Cabinet"), d.group("G", "Group")
    m1, m2 = (d.item(_MOTOR, designation=f"M{n}", at=c1, group=g) for n in (1, 2))
    cable = d.cable(_CABLE, designation="W1", at=c1, group=g)
    cable.core(1, m1["U"], m2["U"])
    cable.core(2, m1["U"], m2["V"])
    _, layout = _lay(parts, d)
    return SimpleNamespace(layout=layout, cable=cable.id, m1=m1.id)


@folded
def _chain() -> SimpleNamespace:
    """Harness, a daisy chain: W1 joins -X1 to -X2, W2 joins -X2 to -X3."""
    parts, d = _design()
    c1, g = d.location("C1", "Cabinet"), d.group("G", "Group")
    harness = d.harness(designation="WH2", at=c1, group=g)
    x1, x2, x3 = (d.item(_MOTOR, designation=f"X{n}", parent=harness, at=c1, group=g) for n in (1, 2, 3))
    d.cable(_CABLE, designation="W1", parent=harness, at=c1).core(1, x1["U"], x2["U"])
    d.cable(_CABLE, designation="W2", parent=harness, at=c1).core(1, x2["V"], x3["U"])
    _, layout = _lay(parts, d)
    return SimpleNamespace(layout=layout, harness=harness.id, ends=(x1.id, x2.id, x3.id))


@folded
def _pair() -> SimpleNamespace:
    """Harness: two independent cables, W1 from -A1 to -B1 and W2 from -A2 to -B2."""
    parts, d = _design()
    c1, g = d.location("C1", "Cabinet"), d.group("G", "Group")
    harness = d.harness(designation="WH3", at=c1, group=g)
    a1, b1, a2, b2 = (d.item(_MOTOR, designation=tag, parent=harness, at=c1, group=g) for tag in ("A1", "B1", "A2", "B2"))
    d.cable(_CABLE, designation="W1", parent=harness, at=c1).core(1, a1["U"], b1["U"])
    d.cable(_CABLE, designation="W2", parent=harness, at=c1).core(1, a2["U"], b2["U"])
    _, layout = _lay(parts, d)
    return SimpleNamespace(layout=layout, harness=harness.id, tops=(a1.id, a2.id))


@folded
def _lone() -> SimpleNamespace:
    """A part-less harness holding one cable: the cable is the subject (model-0148)."""
    parts, d = _design()
    c1, g = d.location("C1", "Cabinet"), d.group("G", "Group")
    harness = d.harness(designation="WH4", at=c1, group=g)
    a, b = (d.item(_MOTOR, designation=tag, parent=harness, at=c1, group=g) for tag in ("A1", "B1"))
    cable = d.cable(_CABLE, designation="W1", parent=harness, at=c1)
    cable.core(1, a["U"], b["U"])
    _, layout = _lay(parts, d)
    return SimpleNamespace(layout=layout, harness=harness.id, cable=cable.id)


@folded
def _shared() -> SimpleNamespace:
    """Harness: W1 core 1 and W2 core 1 both land on -M1:U."""
    parts, d = _design()
    c1, g = d.location("C1", "Cabinet"), d.group("G", "Group")
    harness = d.harness(designation="WH5", at=c1, group=g)
    m1, m2, m3 = (d.item(_MOTOR, designation=f"M{n}", parent=harness, at=c1, group=g) for n in (1, 2, 3))
    d.cable(_CABLE, designation="W1", parent=harness, at=c1).core(1, m1["U"], m2["U"])
    d.cable(_CABLE, designation="W2", parent=harness, at=c1).core(1, m1["U"], m3["U"])
    _, layout = _lay(parts, d)
    return SimpleNamespace(layout=layout, harness=harness.id, m1=m1.id)


def _block(layout, subject):
    """The placed block of the absolute reading of `subject`, or None."""
    return block_of(layout, subject)


def test_a_two_cable_harness_is_one_dashed_box_around_two_solid_ones():
    """One HARNESS box holds two CABLE boxes, W1 left of W2, none touching.

    Probe: draw the dashed box for every harness (the lone test below fails).
    """
    s = _fan_out()
    head = _block(s.layout, s.harness)
    dash = head.harness
    assert dash is not None
    placed = sorted(head.boxes, key=lambda p: p.box.x)
    cables = [p.box for p in placed]
    assert len(cables) == 2
    assert len(head.wires) == 3
    assert placed[0].cable == s.w1
    for box in cables:
        assert dash.x < box.x
        assert box.x + box.width < dash.x + dash.width
        assert dash.y < box.y
        assert box.y + box.height < dash.y + dash.height
    assert all(a.x + a.width < b.x for a, b in pairwise(cables))
    assert head.subject == s.harness
    assert head.width >= dash.x + dash.width
    assert head.height >= dash.y + dash.height


def test_a_lone_cable_harness_has_a_cable_block_and_no_dashed_box():
    """The part-less one-cable harness is its cable; no HARNESS box.

    Probe: draw the dashed box for every harness.
    """
    s = _lone()
    assert _block(s.layout, s.harness) is None
    block = _block(s.layout, s.cable)
    assert block.harness is None
    assert len(block.boxes) == 1


def test_two_cables_landing_on_one_end_draw_one_end_box_with_every_pin_landed():
    """-M1 has one end box; its three pins are landed by either cable.

    Probe: one end box per cable and item.
    """
    s = _fan_out()
    ends = _block(s.layout, s.harness).ends
    assert sorted(e.item for e in ends).count(s.m1) == 1
    (m1,) = (e for e in ends if e.item == s.m1)
    assert m1.top
    assert [cell.landed for cell in m1.cells][:3] == [True] * 3
    assert len(ends) == 3


def test_harness_block_geometry_is_clean():
    """On the grid; no run enters a cable box; no shared stretch."""
    for s in (_fan_out(), _chain(), _pair()):
        block = _block(s.layout, s.harness)
        runs = [run for w in block.wires for run in (w.run_a, w.run_b)]
        assert_on_the_grid(runs)
        assert_no_shared_stretch(runs)
        for placed in block.boxes:
            box = placed.box
            assert_outside_the_box(runs, (box.x, box.y, box.width, box.height))
        for record in (block.harness, *(p.box for p in block.boxes), *block.ends):
            assert all(v % G == 0 for v in (record.x, record.y, record.width, record.height))


def test_a_daisy_chain_draws_with_its_middle_end_below():
    """X1 and X3 on top, X2 below; both cables and both cores drawn.

    Probe: the old rows (the lowest-ranked end alone on top).
    """
    s = _chain()
    block = _block(s.layout, s.harness)
    rows = {e.item: e.top for e in block.ends}
    x1, x2, x3 = s.ends
    assert (rows[x1], rows[x2], rows[x3]) == (True, False, True)
    assert len(block.wires) == 2
    assert len(block.boxes) == 2


def test_two_independent_cables_draw_each_from_its_own_top_end():
    """A1 and A2 on top, B1 and B2 below.

    Probe: the old rows.
    """
    s = _pair()
    block = _block(s.layout, s.harness)
    assert {e.item for e in block.ends if e.top} == set(s.tops)
    assert len(block.wires) == 2


def test_a_short_cable_box_grows_the_pitch_until_its_heading_fits():
    """A one-core cable headed `-W1, 5000 mm` in a harness.

    The pitch is above the plain pitch rule's, and no heading passes its box's edge. Probe: keep
    the pitch at its plain measure.
    """
    s = _short()
    head = _block(s.layout, s.harness)
    tuning = tuning_of(s.frozen)
    cables = {c.cable: c for c in block_cables(s.frozen, s.harness, None)}
    for placed in head.boxes:
        heading = cable_heading(s.frozen, cables[placed.cable])
        wide = text_width_g(heading, height=text_room_on(s.frozen, sheet_format_of(s.frozen, None), LIBRARY)) + 2 * tuning.marker_padding
        assert placed.box.width >= wide
    assert cable_heading(s.frozen, cables[s.w1]).endswith("5000 mm")
    plain = block_pitch(_widest(block_facts_of(s.frozen, s.harness, None, LIBRARY)))
    assert head.pitch > plain
    assert head.pitch % 16 == 0


def _landing(wire, end):
    """The x where `wire` meets `end`'s box: the one run point on the box edge, inside its width."""
    edge = end.y + end.height if end.top else end.y
    points = {p.x for run in (wire.run_a, wire.run_b) for p in run if p.y == edge}
    (x,) = (x for x in points if end.x <= x <= end.x + end.width)
    return x


def test_a_pin_two_cores_land_on_is_a_cell_two_places_wide_with_a_core_in_each():
    """-M1:U holds two cores, so its cell is two pitches wide.

    The cores land at the centres of its two places, one each, and no wire lies on another.
    Probe: give the pin one place (`PinFacts.places` returns 1); the cell is one pitch wide.
    """
    for s, subject in ((_shared(), _shared().harness), (_shared_lone(), _shared_lone().cable)):
        head = _block(s.layout, subject)
        ends, wires = head.ends, head.wires
        (m1,) = [e for e in ends if e.item == s.m1]
        (cell,) = m1.cells
        assert m1.width == 2 * head.pitch
        assert cell.x == m1.x + head.pitch
        assert len(wires) == 2
        assert sorted(_landing(w, m1) for w in wires) == [
            m1.x + head.pitch // 2,
            m1.x + head.pitch // 2 + head.pitch,
        ]
        runs = [run for w in wires for run in (w.run_a, w.run_b)]
        assert_on_the_grid(runs)
        assert_no_shared_stretch(runs)


def _two_cable_facts(*, interleaved: bool):
    """Two cables over one bottom end; with `interleaved`, cable B stands between A's columns."""
    ids = [make_id(Port, (f"p{n}",)) for n in range(6)]
    owner = [make_id(Item, (n,)) for n in ("t1", "t2", "b")]

    wires = [(1, 0, 3), (2, 2 if interleaved else 1, 4), (3, 1 if interleaved else 2, 5)]
    landing = {ids[n]: (make_id(Conductor, (str(key),)),) for key, *ends in wires for n in ends}

    def end(item, *ports, blank=False):
        pins = tuple(PinFacts(port=p, landed=True, marking_width=16, marking="m", cores=landing[p]) for p in ports)
        return EndFacts(item=item, dashed=False, blank=blank, label_width=16, label="e", pins=pins)

    def core(key, a, b):
        return CoreFacts(key=key, conductor=make_id(Conductor, (str(key),)), end_a=a, end_b=b, text_width=16, text="t")

    top = (end(owner[0], ids[0], ids[1]), end(owner[1], ids[2]))
    cables = (
        CableFacts(
            cable=make_id(Item, ("a",)),
            external=False,
            heading_width=16,
            heading="h",
            cores=tuple(core(key, ids[a], ids[b]) for key, a, b in wires[:2]),
        ),
        CableFacts(
            cable=make_id(Item, ("b",)),
            external=False,
            heading_width=16,
            heading="h",
            cores=tuple(core(key, ids[a], ids[b]) for key, a, b in wires[2:]),
        ),
    )
    bottom = (end(owner[2], ids[3], ids[4], ids[5]),)
    return replace(block_facts([(0, 0)]), cables=cables, top=top, bottom=bottom, harness_width=16)


def test_interleaved_cable_columns_get_no_block():
    """Cable A on top pins 1 and 3 with cable B on pin 2 between: no block.

    Probe: drop the overlap test from `cable_boxes`. The side-by-side twin draws.
    """
    assert place_block(_two_cable_facts(interleaved=False)) is not None
    assert place_block(_two_cable_facts(interleaved=True)) is None
