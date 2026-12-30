"""The cable placer's lower band as a channel.

Hand-built facts, no model: F1 is a 1:3 fan-out, F2 a 2:2 swap. Each test names its probe.
"""

from dataclasses import replace
from itertools import permutations

from cable_checks import assert_no_shared_stretch, assert_on_the_grid, assert_outside_the_box
from cable_facts import block_facts

from fransys_layout.engines.cable.place import place_block
from fransys_layout.engines.overview.lanes.plan_channel import plan_channel, plan_links, rise

F2 = [(0, 0), (0, 1), (1, 0), (1, 1)]  # A1-C1, A2-D1, B1-C2, B2-D2: cores 2 and 3 swap columns


def _wires(block):
    """Each core's lower run, from the cable box's foot down to its bottom pin."""
    return [w.run_b[::-1] for w in block.wires]


def _rect(block):
    return (
        block.boxes[0].box.x,
        block.boxes[0].box.y,
        block.boxes[0].box.w,
        block.boxes[0].box.h,
    )


def _bands_below(block):
    return (next(e for e in block.ends if not e.top).y - (block.boxes[0].box.y + block.boxes[0].box.h)) // 8 - 1


def test_swap_draws_one_jog_at_three_tracks():
    """The swap is a cycle; the highest-keyed core jogs, the band holds 3 tracks.

    Probe: `_split` returning None, so the cycle is not broken.
    """
    block = place_block(block_facts(F2))
    assert block is not None
    runs = _wires(block)
    assert sorted(len(r) for r in runs) == [2, 2, 4, 6]
    assert _bands_below(block) == 3
    assert_no_shared_stretch(runs)
    assert_outside_the_box(runs, _rect(block))
    assert_on_the_grid(runs)
    jog = max(runs, key=len)
    assert isinstance(jog, tuple)
    assert jog[0].x == block.wires[2].run_a[0].x  # core 3, the highest key on the cycle


def _shuffled(facts, order):
    cores = tuple(facts.cables[0].cores[i] for i in order)
    return replace(facts, cables=(replace(facts.cables[0], cores=cores),))


def _same_block(one, other):
    """Equal blocks, wires compared by conductor (their listing order follows the cores')."""
    assert replace(one, wires=()) == replace(other, wires=())
    assert {w.conductor: w for w in one.wires} == {w.conductor: w for w in other.wires}


def test_the_plan_does_not_depend_on_the_order_the_cores_are_listed():
    """Layout invariant 5: every core listing order gives the same block. The jog and the tracks
    follow core keys, not list position. Positive: each case bends, one jogs.

    Probe: `plan_channel` taking a core's list position as its key (no sort by key).
    """
    for cores in (F2, [(0, 2), (0, 0), (0, 1), (0, 2), (0, 2)]):
        facts = block_facts(cores)
        base = place_block(facts)
        assert base is not None
        assert any(len(w.run_b) > 2 for w in base.wires)
        for order in permutations(range(len(cores))):
            other = place_block(_shuffled(facts, order))
            assert other is not None
            _same_block(base, other)


def test_a_links_second_pin_a_jogs_first_half_and_every_end_in_a_span_keep_their_demands():
    """Probe: `_above` pinning a link by its first pin only, or dropping the half-over-half demand; `_within` giving only the first end."""
    link = plan_channel([(1, 48, 80), (2, 16, 48)], {2}, pitch=8)
    jog = plan_channel([(1, 32, 16), (2, 32, 0), (3, 0, 32), (4, 16, 0)], pitch=8)
    span = plan_channel([(1, 0, 32), (2, 16, 64), (3, 80, 48)], spans=True, pitch=8)
    assert link is not None
    assert jog is not None
    assert span is not None
    assert (link.tracks, jog.tracks, span.tracks) == ((1, 2), (4, 2, 1, 5, 3, 4), (2, 1, 2))


def test_a_link_track_has_head_more_room_above_it():
    """`rise` adds `head` once for each link track at or above `level`, a track `pitch` apart.

    Probe: `rise` ignoring `head`, or typing its own pitch in place of the plan's.
    """
    plan = plan_channel([(1, 16, 48), (2, 16, 80)], {1}, pitch=8)
    assert plan is not None
    assert (plan.count, rise(plan, 1, 16), rise(plan, 2, 16)) == (2, 8, 32)  # link on track 2
    assert rise(plan, 2, 0) == 16
    unlinked = plan_channel([(1, 16, 48), (2, 16, 80)], pitch=8)
    assert unlinked is not None
    assert rise(unlinked, 2, 16) == 16  # no link track, no head
    wide = plan_channel([(1, 16, 48), (2, 16, 80)], pitch=16)
    assert wide is not None
    assert rise(wide, 2, 0) == 32


def test_plan_links_fills_tracks_by_left_edge():
    """The upper band: disjoint links share track 1, an overlapping one takes track 2, and links
    that only touch at an x overlap. The answer follows the input order.

    Probe: `plan_links` filling by core key instead of by left edge.
    """
    assert plan_links([(1, 16, 80), (2, 32, 48), (3, 96, 120)]) == (1, 2, 1)
    assert plan_links([(1, 16, 48), (2, 48, 80)]) == (1, 2)
    assert plan_links([(1, 96, 120), (2, 16, 80)]) == (1, 1)
    assert plan_links([]) == ()


def _tracks(cores, *, spans=False):
    plan = plan_channel(cores, spans=spans, pitch=8)
    assert plan is not None
    return plan.tracks


def test_spans_put_the_net_that_starts_inside_another_above_it():
    """Two nets run down; the one starting inside the other's span bends first, `spans` only.

    Probe: `_spanned` returning no demands.
    """
    cores = [(1, 16, 48), (2, 32, 96)]
    assert _tracks(cores) == (1, 2)
    assert _tracks(cores, spans=True) == (2, 1)


def test_spans_leave_a_pair_that_must_cross_to_the_plain_plan():
    """Net 1 runs down and net 2 up across it: they cross on any tracks, so `spans` leaves them as
    the plain plan has them, and still orders the independent pair 3 and 4.

    Probe: `_spanned` keeping the two asks of such a pair.
    """
    cores = [(1, 32, 96), (2, 64, 16), (3, 112, 144), (4, 128, 208)]
    assert _tracks(cores) == (2, 1, 1, 2)
    assert _tracks(cores, spans=True) == (2, 1, 2, 1)
