"""R428: a jog nest's bend row skips the rows the page already holds and the bodies it would run through."""

import pytest

from fransys_layout.core.clearance import Keep, KeepKind, footprint_keeps
from fransys_layout.core.jog_rows import bend_rows, taken_rows
from fransys_layout.core.values import Box

NONE = frozenset[str]()
ROWS = [572, 580, 588, 596]  # y0 564 and a grid step of 8


def _rows(ys, spans, taken, keeps=()):
    return [r for level in bend_rows(ys, spans, taken, (keeps, {}, False), grid=8) for r in level]


def test_a_level_beside_a_taken_run_picks_the_next_free_row() -> None:
    taken = [(572, 500, 700)]  # y0 564 + one grid step of 8 is the first row
    assert _rows(ROWS, [[(660, 676, NONE)]], []) == [0]
    assert _rows(ROWS, [[(660, 676, NONE)]], taken) == [1]


def test_a_taken_run_off_the_grid_blocks_the_grid_row_it_shares_a_cell_with() -> None:
    """KI-416: 574 and 572 are one 8-unit cell, so a stair row at 572 is not free."""
    assert _rows(ROWS, [[(500, 596, NONE)]], [(574, 580, 676)]) == [1]


def test_a_run_elsewhere_in_x_or_y_does_not_move_the_row() -> None:
    assert _rows(ROWS, [[(660, 676, NONE)]], [(572, 800, 900), (580, 600, 700)]) == [0]


def test_a_wire_end_on_the_row_is_taken_and_the_levels_keep_their_order() -> None:
    taken = [(572, 668, 668)]
    assert _rows(ROWS, [[(660, 676, NONE)], [(600, 640, NONE)]], taken) == [1, 2]


def test_no_free_row_in_the_room_returns_none() -> None:
    taken = [(572, 0, 999), (580, 0, 999)]
    assert _rows(ROWS[:2], [[(660, 676, NONE)]], taken) == [None]


def test_only_horizontal_segments_are_taken_runs() -> None:
    assert taken_rows([((0, 8), (40, 8)), ((4, 0), (4, 20)), ((6, 6), (6, 6))]) == ((8, 0, 40),)


@pytest.mark.rule("ROUTING")
def test_a_bend_row_across_another_nets_footprint_is_refused_but_its_own_is_not() -> None:
    keeps = tuple(footprint_keeps((("", "K9"),), Box(650, 570, 40, 20)))  # rows 572, 580 and 588 run through it
    assert _rows(ROWS, [[(660, 676, NONE)]], [], keeps) == [3]
    assert _rows(ROWS, [[(660, 676, frozenset({"K9"}))]], [], keeps) == [0]


def test_a_bend_row_along_a_body_outline_is_refused_so_the_leg_is_drawn_on_the_next_row() -> None:
    """CFH-CND-1: a Z bent on a body's top edge is a body hit, so its wire was lost; the row beyond the edge is taken."""
    body = Keep("", Box(650, 580, 40, 4), KeepKind.BODY, "M1", None, None, ())  # its top edge is row 580, its body ends above row 588
    assert _rows(ROWS, [[(660, 676, NONE)]], [(572, 0, 999)], (body,)) == [2]


def test_a_bend_row_whose_leg_runs_along_a_body_is_refused_so_the_leg_clears_it() -> None:
    """KEEP-OUT: a Z's vertical leg on a body's edge is a body hit, its wire lost; the row below the body takes it (R428)."""
    body = Keep("", Box(576, 96, 32, 32), KeepKind.BODY, "J1", None, None, ())  # the leg at x 608 runs down its right edge
    ys, hard = [56, 64, 136, 144], ((body,), {}, False)
    assert bend_rows(ys, [[(608, 632, NONE)]], [], hard, grid=8) == [[0]]
    assert bend_rows(ys, [[(608, 632, NONE, ((632, 48), (608, 216)), "n")]], [], hard, grid=8) == [[2]]


def test_a_footprint_a_leg_runs_through_does_not_move_the_row_only_a_body_does() -> None:
    """A leg is held to `body_hit`'s rule: text room (a footprint) is no obstacle to it."""
    foot = Keep("", Box(576, 96, 40, 32), KeepKind.FOOTPRINT, "J1", None, None, ())
    spans = [[(608, 632, NONE, ((632, 48), (608, 216)), "n")]]
    assert bend_rows([56, 64, 136, 144], spans, [], ((foot,), {}, False), grid=8) == [[0]]


def test_a_leads_row_is_free_for_a_jog_of_its_own_net_only() -> None:
    """WIRE-OVER-CUT-TAG: a foreign wire on a lead's row would look like a joint."""
    lead = [(572, 500, 700, "a")]
    assert _rows(ROWS, [[(660, 676, NONE, (), "a")]], lead) == [0]
    assert _rows(ROWS, [[(660, 676, NONE, (), "b")]], lead) == [1]


def test_a_row_on_the_jogs_own_reference_is_taken_last_though_its_leg_runs_through_it() -> None:
    """MARKER-FREE-SIDE: the exception for a mark over one of the jog's own legs is gone."""
    mark = Keep("", Box(650, 570, 40, 4), KeepKind.MARKER, "K9", None, None, ())  # over both legs, on row 572 alone
    span = [[(660, 676, frozenset({"K9"}), ((660, 556), (676, 620)), "n")]]
    assert _rows(ROWS, span, [], (mark,)) == [1]
    assert _rows(ROWS[:1], span, [], (mark,)) == [0]
