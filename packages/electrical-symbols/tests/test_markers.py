"""The reference markers are symbol data (es-0072): three symbols, one wire style, one text rule.

The expected values are the ones the geometry bar (ELECTRICAL-MARKERS, Ruling 5) found equal to
what render draws today: sizes in module units (8 G), text points under `text_block = "grid"`.
"""

import pytest
from symdef import Orientation, Polyline, Weight, body_box, fitted_symbol, orient, slot_lines, stretch, wire

from electrical_symbols import LIBRARY

FIT_HEIGHT = 1.0
DRAW_HEIGHT = 2.4691 / 2.5
KEYS = ("reference-arrow", "reference-arrow-turned", "reference-box")


def _fitted(key, text, orientation=Orientation.R0):
    return orient(fitted_symbol(LIBRARY.symbols[key], {"ref": text}, LIBRARY, FIT_HEIGHT), orientation)


def _text_points(symbol, text):
    placed = slot_lines(symbol.slots[0], text, DRAW_HEIGHT, LIBRARY.font, LIBRARY.grid)
    return [(p.point.x, p.point.y, p.anchor, p.turned) for p in placed]


def _outline(symbol):
    return [(p.x, p.y) for p in symbol.elements[0].points]


def test_the_library_holds_the_markers_and_their_rules() -> None:
    assert all(key in LIBRARY.symbols for key in KEYS)
    assert LIBRARY.font.text_block == "grid"
    assert [w.id for w in LIBRARY.wires if w.id == "marker"] == ["marker"]


def test_the_marker_wire_is_a_solid_normal_line() -> None:
    drawn = wire(LIBRARY, "marker", [(0, 0), (1, 0)])
    line = drawn.elements[0]
    assert isinstance(line, Polyline)
    assert (line.weight, line.style.value) == (Weight.NORMAL, "solid")


def test_an_arrow_grows_with_its_text_and_centres_it_at_floor_of_half_its_width() -> None:
    text = "-W1 → -H1 p2:1B"  # 67 G wide, odd: the centre is 33 divisions from the edge
    arrow = _fitted("reference-arrow", text)
    box = body_box(arrow, LIBRARY.font)
    assert (box.width, box.height) == (8.375, 1.5)
    assert _outline(arrow) == [(0, 0), (0.375, -0.75), (8.375, -0.75), (8.375, 0.75), (0.375, 0.75)]
    ((x, y, anchor, turned),) = _text_points(arrow, text)
    assert (anchor, turned) == ("middle", False)
    assert (x, y) == pytest.approx((4.125, 0.2503749))


@pytest.mark.rule("NAMED")
@pytest.mark.rule("ROTATED-REFERENCES")
@pytest.mark.parametrize(
    ("orientation", "end", "text_y", "side"),
    [
        pytest.param(Orientation.R0, 5.875, 0.375, "end", marks=pytest.mark.rule("ROTATED-REFERENCES"), id="ROTATED-REFERENCES"),
        (Orientation.R180, -5.875, -0.375, "start"),
    ],
)
def test_a_turned_arrow_reads_along_the_wire_south_or_north(orientation, end, text_y, side) -> None:
    text = "#99-p99:8F"  # layout's widest reference: 47 G
    arrow = _fitted("reference-arrow-turned", text, orientation)
    ((x, y, anchor, turned),) = _text_points(arrow, "#1-p4:1A")
    assert turned
    assert anchor == side  # the corner slot (SE) hangs the text from the shoulder, below the slanted top edge
    assert (x, y) == pytest.approx((0.2503749, text_y))
    assert max(_outline(arrow), key=lambda p: abs(p[1]))[1] == end


def test_a_box_holds_one_or_several_lines_centred() -> None:
    one = _fitted("reference-box", "-W1 → -H1 p5:2B, -X4 p1:4D")
    assert _outline(one) == [(0, 0), (13.375, 0), (13.375, 1.5), (0, 1.5)]
    ((x, y, _, _),) = _text_points(one, "-W1 → -H1 p5:2B, -X4 p1:4D")
    assert (x, y) == pytest.approx((6.625, 1.0003749))
    two = "a\nbbbbbbbbbbbbbbbbbbbbbbbbbbb"
    box = body_box(_fitted("reference-box", two), LIBRARY.font)
    assert (box.width, box.height) == (16.0, 2.5)
    rows = [y for _, y, _, _ in _text_points(_fitted("reference-box", two), two)]
    assert rows == pytest.approx([1.0003749, 2.0003749])


@pytest.mark.rule("BUNDLE-ARROW")
@pytest.mark.parametrize("lanes", [1, 2, 3])
def test_every_lane_of_a_bundle_ends_on_the_arrows_flat_edge(lanes) -> None:
    """The upright arrow's wire-facing edge is one straight edge from the first lane to the last (R2392, R3544).

    The turned arrow is not tested: it stretches on x for its text lines, never for lanes (R6919).
    """
    symbol = LIBRARY.symbols["reference-marker"]
    grown = stretch(symbol, "y", body_box(symbol, LIBRARY.font).height + lanes - 1, grid=LIBRARY.grid)
    first, last = _outline(grown)[0], _outline(grown)[-1]
    assert first[0] == last[0] == 0  # the edge lies on the wire's line; lanes stand 1 apart from 0
    assert first[1] <= 0
    assert last[1] >= lanes - 1
