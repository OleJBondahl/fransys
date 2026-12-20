"""The cable placer's bands: only the lower band grows, one track at a time.

Hand-built facts, no model. Each test names the probe that must make it fail.
"""

from dataclasses import replace

from cable_facts import block_facts

from fransys_layout.engines.cable.place import place_block, place_tracks
from fransys_layout.geometry import WIRING_GRID

G = WIRING_GRID
ROW = 2 * G  # the house end row (`cable_end_row` 2)
_STRAIGHT = [(0, 0), (0, 0), (0, 0)]


def _placed(facts, tracks):
    block = place_tracks(facts, tracks)
    assert block is not None
    return block


def _bands(block):
    top = next(e for e in block.ends if e.top)
    bottom = next(e for e in block.ends if not e.top)
    return top, bottom, bottom.y - (block.boxes[0].box.y + block.boxes[0].box.h)


def test_one_track_is_the_block_with_a_2g_band_each_side():
    """One track keeps the block's geometry: a 2G band each side of the 4G box.

    Probe: the lower band constant changed from 2G.
    """
    top, bottom, lower = _bands(_placed(block_facts(_STRAIGHT), 1))
    assert (top.y, lower) == (ROW, 2 * G)
    assert place_block(block_facts(_STRAIGHT)) == _placed(block_facts(_STRAIGHT), 1)
    box = _placed(block_facts(_STRAIGHT), 1).boxes[0].box
    assert bottom.y == 3 * ROW + box.h + 2 * G


def test_only_the_lower_band_grows():
    """Three tracks: the lower band is 4G, the upper band, the box and the top row stay.

    Probe: `_place_rows` growing the band above the cable box too.
    """
    one = _placed(block_facts(_STRAIGHT), 1)
    three = _placed(block_facts(_STRAIGHT), 3)
    top1, _, lower1 = _bands(one)
    top3, _, lower3 = _bands(three)
    assert (lower1, lower3) == (2 * G, 4 * G)
    assert (top3.y, three.boxes) == (top1.y, one.boxes)
    assert three.height == one.height + 2 * G
    for a, b in zip(one.wires, three.wires, strict=True):
        assert a.run_a == b.run_a  # the upper run is the same
        assert b.run_b[0].y - a.run_b[0].y == 2 * G  # the lower run's foot moved down


def test_the_end_row_and_the_least_box_come_from_the_facts():
    """The end row sets the end box's height and the box's y; the least box height floors the box.

    Probe: `end_row` or `box_least` ignored by the placer.
    """
    wide = replace(block_facts(_STRAIGHT), end_row=3, box_least=14)
    block = _placed(wide, 1)
    top, _, _ = _bands(block)
    assert (top.y, top.height, block.boxes[0].box.y, block.boxes[0].box.h) == (3 * G, 3 * G, 9 * G, 14 * G)
