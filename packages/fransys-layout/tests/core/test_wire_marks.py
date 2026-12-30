"""A pin's own lead and the free spot of a text along it."""

from fransys_layout.core import Box, MarkPage, Size, dot_runs, pin_leads, place_marks

_SIZE = Size(10, 4)
_AREA = Size(200, 200)


def _edges(*steps: tuple[tuple[int, int], tuple[int, int]], lanes: int = 0) -> dict[frozenset[tuple[int, int]], frozenset[int]]:
    return {frozenset(step): frozenset({lanes}) for step in steps}


def _page(edges: dict[frozenset[tuple[int, int]], frozenset[int]], *solids: Box) -> MarkPage:
    return MarkPage(tuple(edges), solids, (), _AREA, 1)


def test_a_lead_runs_from_a_pin_to_the_first_dot_and_a_wide_run_is_no_lead() -> None:
    """Fails if a lead reads past a dot, a dot with three edges gets a lead, or a two-lane run is one."""
    run = [((10, 10), (10, 40)), ((10, 40), (50, 40)), ((50, 40), (90, 40)), ((50, 40), (50, 80))]
    stops = {(10, 10), (50, 40), (90, 40), (50, 80)}
    leads = pin_leads(_edges(*run), [1], stops)
    assert sorted(leads) == [(10, 10), (50, 80), (90, 40)]
    assert leads[10, 10].segments == (((10, 10), (10, 40)), ((10, 40), (50, 40)))
    assert leads[10, 10].pins == ((10, 10),)
    assert pin_leads(_edges(*run, lanes=1), [1, 2], stops) == {}


def test_a_text_stands_level_above_a_flat_run_and_beside_an_upright_one() -> None:
    """Fails if the box leaves the middle of its segment, its gap, or its side."""
    for run, box in ((((20, 50), (80, 50)), Box(45, 45, 10, 4)), (((50, 20), (50, 80)), Box(51, 48, 10, 4))):
        edges = _edges(run)
        lead = pin_leads(edges, [1], set(run))[run[0]]
        assert place_marks([("w", _SIZE, (lead,))], _page(edges)) == ({"w": box}, ())


def test_a_text_is_never_as_near_another_wire_as_its_own_and_a_covered_lead_gets_none() -> None:
    """Fails if a spot between two wires is taken, or a second text is put on a lead already marked."""
    run, other = ((50, 20), (50, 80)), ((62, 20), (62, 80))
    edges = _edges(run, other)
    lead = pin_leads(edges, [1], set(run))[run[0]]
    placed, unplaced = place_marks([("a", _SIZE, (lead,)), ("b", _SIZE, (lead,))], _page(edges))
    assert (placed, unplaced) == ({"a": Box(39, 48, 10, 4)}, ())
    assert place_marks([("a", _SIZE, (lead,))], _page(edges, Box(0, 0, 49, 200))) == ({}, ("a",))


def test_a_text_keeps_the_gap_from_a_solid_while_its_lead_has_such_a_spot() -> None:
    """Fails if a spot touching a solid is taken before a clear one, or a lead with only such spots gets no text."""
    run = ((50, 20), (50, 80))
    lead = pin_leads(_edges(run), [1], set(run))[run[0]]
    for solids, box in (([Box(39, 52, 22, 4)], Box(51, 47, 10, 4)), ([Box(0, 0, 39, 200), Box(61, 0, 9, 200)], Box(51, 48, 10, 4))):
        assert place_marks([("w", _SIZE, (lead,))], _page(_edges(run), *solids)) == ({"w": box}, ())


def test_a_run_between_two_dots_holds_the_pins_past_one_end() -> None:
    """Fails if a run from a pin is a dot run, or its side does not part the pins before the run from those past it."""
    line = [((10, 10), (10, 40)), ((10, 40), (50, 40)), ((50, 10), (50, 40)), ((50, 40), (90, 40)), ((90, 10), (90, 40)), ((90, 40), (130, 40))]
    stops = {(10, 10), (50, 10), (90, 10), (130, 40)}
    (run,) = dot_runs(_edges(*line), [1], stops)
    assert run.segments == (((50, 40), (90, 40)),)
    assert set(run.pins) == stops
    assert run.side & stops in ({(10, 10), (50, 10)}, {(90, 10), (130, 40)})
    a, b, c, d = sorted(stops)
    assert [(p in run.side) != (q in run.side) for p, q in ((a, c), (a, d), (a, b), (b, c))] == [True, True, False, True]  # star, then chain
    assert dot_runs(_edges(*line, ((50, 40), (50, 70)), ((50, 70), (90, 70)), ((90, 70), (90, 40))), [1], stops) == []  # a loop
    assert dot_runs(_edges(*line, lanes=1), [1, 2], stops) == []
