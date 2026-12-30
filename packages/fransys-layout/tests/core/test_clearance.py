"""One clearance predicate: which keep boxes a probe box hits (layout-0394)."""

from __future__ import annotations

import pytest

from fransys_layout.core import clearance
from fransys_layout.core.annex import free_spot, split_ink
from fransys_layout.core.clearance import Keep, KeepKind, Own, fan_own, own_end, reach, room, through
from fransys_layout.core.flow_values import Attach, Fan
from fransys_layout.core.values import Box, PinRef


def _keep(box: Box, owner: str = "S1", node: str = "") -> Keep:
    return Keep(node=node, box=box, kind=KeepKind.FOOTPRINT, owner=owner)


@pytest.mark.parametrize(("hit", "miss"), [(Box(10, 0, 5, 5), Box(11, 0, 5, 5)), (Box(0, 10, 5, 5), Box(0, 11, 5, 5))])
def test_touch_is_a_hit_on_an_edge_and_not_past_it(hit: Box, miss: Box) -> None:
    assert room(Box(0, 0, 10, 10), [_keep(hit)]) == (_keep(hit),)
    assert room(Box(0, 0, 10, 10), [_keep(miss)]) == ()


def test_own_skips_by_owner() -> None:
    keep = _keep(Box(10, 0, 5, 5), owner="A1")
    assert room(Box(0, 0, 10, 10), [keep], own=Own({"A1"})) == ()
    assert room(Box(0, 0, 10, 10), [keep], own=Own({"B2"})) == (keep,)


def test_zero_width_probe_inside_a_keep_hits() -> None:
    keep = _keep(Box(0, 0, 10, 10))
    assert room(Box(3, 2, 0, 0), [keep]) == (keep,)


def test_zero_height_probe_on_a_keep_top_edge_hits() -> None:
    keep = _keep(Box(0, 10, 10, 5))
    assert room(Box(2, 10, 4, 0), [keep]) == (keep,)
    assert room(Box(2, 9, 4, 0), [keep]) == ()


def test_keep_with_node_adds_node_y() -> None:
    keep = _keep(Box(0, 2, 10, 5), node="row")
    y = {"row": 20}
    assert room(Box(0, 25, 1, 1), [keep], y=y) == (keep,)
    assert room(Box(0, 28, 1, 1), [keep], y=y) == ()


def test_result_keeps_input_order() -> None:
    first = _keep(Box(0, 0, 10, 10), owner="A")
    second = _keep(Box(2, 2, 3, 3), owner="B")
    third = _keep(Box(5, 5, 3, 3), owner="C")
    result = room(Box(0, 0, 10, 10), [third, first, second])
    assert result == (third, first, second)


@pytest.mark.parametrize(
    ("start", "side", "gap", "expected"),
    [(12, "below", 0, 18), (12, "below", 3, 21), (25, "above", 0, 15), (25, "above", 3, 18), (40, "below", 0, 0), (5, "above", 0, 0)],
)
def test_reach_with_and_without_gap_and_clamped_at_zero_beyond_the_far_edge(start: int, side: str, gap: int, expected: int) -> None:
    assert reach(start, [_keep(Box(0, 10, 5, 20))], side, gap) == expected


def test_fan_own_is_the_attached_symbols() -> None:
    drive, leg = (
        Attach(None, 0, 0, PinRef("A1", "p"), net="n"),
        Attach("c", 0, 0, PinRef("B2", "q"), net="n"),
    )
    fan = Fan("f", ("n",), (drive,), (leg,), None, 1, "above")
    assert fan_own(fan) == frozenset({"A1", "B2"})


def test_fan_own_adds_the_cells_of_given_columns() -> None:
    fan = Fan("f", ("n",), (Attach(None, 0, 0, PinRef("A1", "p"), net="n"),), (), None, 1, "above")
    assert fan_own(fan, [["C1", "C2"], ["D1"]]) == frozenset({"A1", "C1", "C2", "D1"})


def _wire_exempt(port: tuple[int, int], points: tuple[tuple[int, int], ...]) -> bool:
    return own_end(port, points[0]) or own_end(port, points[-1])


def test_own_end_exempts_a_wire_ending_at_the_port_point() -> None:
    assert _wire_exempt((4, 2), ((9, 9), (4, 2)))
    assert _wire_exempt((2, 2), ((2, 2), (9, 9)))


def test_own_end_does_not_exempt_a_wire_passing_through_the_port_point() -> None:
    assert not _wire_exempt((2, 2), ((0, 2), (2, 2), (9, 2)))


def test_own_end_does_not_exempt_a_foreign_point() -> None:
    assert not _wire_exempt((2, 2), ((1, 1), (3, 3)))


def _body() -> tuple[Keep, ...]:
    return (Keep("", Box(0, 0, 16, 16), KeepKind.BODY, "T"),)


def test_a_run_meets_a_body_only_at_its_own_end_pin() -> None:
    body, pins = _body(), {"T": ((8, 0), (8, 16), (16, 16))}
    assert room(Box(8, 0, 0, 0), body, own=Own(wire=(((8, 0),), pins))) == ()  # a point on its own pin
    assert room(Box(8, 0, 0, 16), body, own=Own(frozenset({"T"}), wire=(((8, 0), (8, 40)), pins))) == body  # the interior
    assert room(Box(0, 16, 16, 0), body, own=Own(wire=(((0, 16),), pins))) == body  # an edge run over the foreign pin (8, 16)
    assert room(Box(0, 16, 16, 0), body, own=Own(wire=(((16, 16),), {"T": ((16, 16),)}))) == ()  # an edge run into its own pin
    assert room(Box(0, 16, 16, 0), body, own=Own(wire=(((0, 16),), {"T": ((8, 0),)}))) == body  # the end is no pin of the body
    assert room(Box(16, 16, 8, 0), body, own=Own(wire=(((24, 16),), {"T": ((8, 0),)}))) == ()  # a point on a foreign corner is looks (R1164)


def test_through_reads_a_diagonal_as_the_true_segment() -> None:
    box = Box(0, 0, 16, 16)
    assert through((-8, 8), (8, -8), box, (), ()) is False  # touches the corner (0, 0) only
    assert through((-4, 20), (20, -4), box, (), ())  # crosses the interior
    assert not through((-8, 20), (20, 24), box, (), ())  # clear of the body
    assert through((0, 0), (16, 16), box, (), ())  # along the diagonal
    assert through((-2, 6), (22, 6), box, (), ())  # orthogonal, through
    assert through((0, 16), (16, 16), box, (), ())  # along an edge, no pin
    assert not through((16, 16), (24, 16), box, (), ())  # a corner touch is looks


@pytest.mark.rule("BUNDLE-LEGS")
@pytest.mark.parametrize(
    ("probe", "keep_box", "hit"),
    [
        (Box(0, 0, 5, 10), Box(5, -3, 0, 20), 1),  # a thin keep keeps its true extent, so a probe reaching it hits
        (Box(0, 0, 5, 10), Box(5, -3, 1, 20), 1),
        (Box(0, 0, 10, 10), Box(5, -3, 0, 20), 1),
        (Box(0, 0, 4, 10), Box(5, -3, 0, 20), 0),
        (Box(0, 0, 4, 10), Box(5, -3, 1, 20), 0),
        (Box(0, 0, 10, 10), Box(10, 0, 8, 8), 0),  # an area touching a keep's edge is clear
        (Box(0, 8, 20, 0), Box(4, 8, 8, 8), 0),  # a zero-height run on a keep's edge is clear
        (Box(0, 12, 20, 0), Box(4, 8, 8, 8), 1),  # one through its interior hits
    ],
)
def test_open_edge_hits_the_interior_and_a_thin_keep_at_its_true_extent(probe: Box, keep_box: Box, hit: int) -> None:
    keep = _keep(keep_box)
    assert room(probe, [keep], edge="open") == (keep,) * hit


def test_own_never_skips_a_kind_in_kept() -> None:
    anchor = Keep("", Box(10, 0, 5, 5), KeepKind.ANCHOR, "A1")
    assert room(Box(0, 0, 10, 10), [anchor], own=Own({"A1"})) == ()
    assert room(Box(0, 0, 10, 10), [anchor], own=Own({"A1"}, {KeepKind.ANCHOR})) == (anchor,)


def test_a_wire_with_an_end_at_the_origin_is_the_markers_own() -> None:
    wire = Keep("", Box(10, 0, 5, 0), KeepKind.WIRE, "n", None, None, ((10, 0), (15, 0)))
    assert room(Box(0, 0, 10, 10), [wire]) == (wire,)
    assert room(Box(0, 0, 10, 10), [wire], own=Own(end=(10, 0))) == ()
    assert room(Box(0, 0, 10, 10), [wire], own=Own(end=(11, 0))) == (wire,)


def test_tags_edge_clears_a_touching_marker_box_only() -> None:
    marker, footprint = (Keep("", Box(10, 0, 5, 5), kind, "S1") for kind in (KeepKind.MARKER, KeepKind.FOOTPRINT))
    assert room(Box(0, 0, 10, 10), [marker, footprint], "tags") == (footprint,)
    assert room(Box(0, 0, 10, 10), [marker, footprint]) == (marker, footprint)


def test_a_wire_run_never_skips_a_body_by_owner_but_a_footprint_it_does() -> None:
    body, foot = (Keep("", Box(0, 0, 16, 32), kind, "T") for kind in (KeepKind.BODY, KeepKind.FOOTPRINT))
    own = Own({"T"}, wire=(((8, 0), (8, 40)), {}))
    assert room(Box(8, 0, 0, 16), [body, foot], own=own) == (body,)


def test_the_quick_no_equals_the_exact_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    """R6841: touching, edge, corner, slanted and zero-length runs, on a full, a thin and a flat box."""
    points = [(x, y) for x in (8, 10, 11, 14, 16) for y in (8, 10, 11, 14, 16)]
    boxes = (Box(10, 10, 4, 4), Box(10, 10, 1, 4), Box(10, 10, 4, 0))
    cases = [(a, b, box) for a in points for b in points for box in boxes]
    tests = (clearance._meets, clearance.through_interior)
    quick = [f(*c) for f in tests for c in cases]
    monkeypatch.setattr(clearance, "_apart", lambda *_: False)
    assert quick == [f(*c) for f in tests for c in cases]
    assert set(quick) == {True, False}


@pytest.mark.rule("TEXT")
def test_two_texts_on_one_reading_line_keep_a_gap_and_stacked_lines_may_touch() -> None:
    """Fails if an end-to-end touch is a free spot, level or turned, or a stacked or corner one is not."""
    for tall, (w, h), along, across in ((False, (30, 8), (30, 0), (0, 8)), (True, (8, 30), (0, 30), (8, 0))):
        ink = split_ink([Keep("", Box(0, 0, w, h), KeepKind.TEXT, "")])
        assert not free_spot(Box(*along, w, h), ink, None), tall
        assert free_spot(Box(*across, w, h), ink, None), tall
        assert free_spot(Box(w, h, w, h), ink, None), tall
