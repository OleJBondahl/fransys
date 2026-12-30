"""Field case: ten lamps on one potential, bridged on strip X1 of a part whose connection point takes two conductors.
The bug: each conductor opens a new terminal, so the run has ten; the owner wants a terminal added only when all its points are full (R5354).
Ruling R5367: an internal run fills internal then external side, two per terminal, so five; interface=True keeps ten (R5518). R7459: units by part."""

from typing import Any, NamedTuple

import fransys as fr
import pytest
from _expected_codes import expect_codes
from _field_designs import fc_design
from _model_build_cover import cabinet_document
from fransys.colours import BU
from fransys_author import AuthorError

from fransys_model.derive import terminal_rows
from fransys_model.vocab.tables import items

LOADS = 10


class _Io(NamedTuple):
    feed: Any


PART = "DEMO-TB-2.5-TWIN"
QUATTRO = "DEMO-TB-2.5-QUATTRO"  # two clamping units on each side


def _loads(d: Any, feed: Any, loads: int, through: int = 0) -> None:
    """`loads` lamps end on `feed` and `through` lamps hang on its far side, every lamp returning on X2."""
    back = d.terminal_strip("X2", PART).run("0V", bridged=True)
    for n in range(loads):
        h = d.device(f"H{n + 1}", "DEMO-LAMP-24")
        fr.series(feed, h.lamp[1], wire=(BU, 0.5))
        fr.series(h.lamp[2], back, wire=(BU, 0.5))
    for n in range(through):
        s, h = d.device(f"S{n + 1}", "DEMO-LAMP-24"), d.device(f"T{n + 1}", "DEMO-LAMP-24")
        fr.series(s.lamp[1], feed, h.lamp[1], wire=(BU, 0.5))
        fr.series(s.lamp[2], back, wire=(BU, 0.5))
        fr.series(h.lamp[2], back, wire=(BU, 0.5))


def _counts(d: Any, cab: Any, *, unit: bool = False) -> list[tuple[int, int]]:
    """`(internal, external)` conductor counts of each terminal of X1."""
    built = fr.build(d, cabinet_document(cab))
    if unit:
        expect_codes(built, "UNPRINTED_SET")  # the document prints the cabinet, not the unit's location
    model = built.model
    (strip_id,) = (i.id for i in items(model).values() if i.tag is not None and i.tag.text == "X1")
    return [(len(r.internal), len(r.external)) for r in terminal_rows(model, strip_id)]


def _rows(loads: int = LOADS, *, through: int = 0, named: bool = False, plain: bool = False, part: str = PART) -> list[tuple[int, int]]:
    d = fc_design("Fill", location="CAB", date="2026-12-16")
    cab = d.location("CAB", "Cabinet")
    strip = d.terminal_strip("X1", part)
    feed = strip if plain else strip.run("24V", 3, bridged=True) if named else strip.run("24V", bridged=True)
    with d.group("G", "Group"):
        if named:
            n1 = d.device("N1", "DEMO-LAMP-24")
            fr.series(feed[1].inner, n1.lamp[1], wire=(BU, 0.5))
            fr.series(n1.lamp[2], d.terminal_strip("X3", PART).run("0V", bridged=True), wire=(BU, 0.5))
        _loads(d, feed, loads, through)
    return _counts(d, cab)


def _boundary_rows(loads: int = LOADS, *, outside: int = 0, through: int = 0, part: str = PART, breaker: bool = False) -> list[tuple[int, int]]:
    @fr.unit("demo-fill", revision=1, interface_version=1, date="2026-12-17", text="x", by="AB")
    def build(u: Any) -> _Io:
        feed = u.terminal_strip("X1", part).run("24V", bridged=True, interface=True)
        _loads(u, feed, loads, through)
        return _Io(feed)

    d = fc_design("Fill", location="CAB", date="2026-12-16")
    cab = d.location("CAB", "Cabinet")
    unit = d.add(build, "U1")
    if outside:
        _loads(d, unit.feed, outside)
    if breaker:  # one call of width 2
        fr.series(d.device("F1", "DEMO-MCB-2P").main, unit.feed, wire=(BU, 0.5))
    return _counts(d, cab, unit=True)


def test_ten_loads_on_one_bridged_run_take_five_terminals_of_two_conductors() -> None:
    assert _rows() == [(1, 1)] * 5  # measured 10 terminals


def test_the_same_run_with_interface_keeps_its_side_and_its_ten_terminals() -> None:
    assert _boundary_rows() == [(1, 0)] * LOADS


def test_a_series_that_passes_through_needs_both_sides_of_one_terminal_free() -> None:
    assert _rows(1, through=1) == [(1, 0), (1, 1)]


def test_a_terminal_named_by_number_is_never_filled() -> None:
    assert _rows(3, named=True) == [(1, 0), (1, 1), (1, 0)]


def test_a_plain_strip_keeps_one_terminal_per_connection() -> None:
    assert len(_rows(3, plain=True)) == 3


def test_a_bridged_run_in_a_parallel_in_mid_series_takes_both_sides_of_one_terminal() -> None:
    d = fc_design("Fill", location="CAB", date="2026-12-16")
    feed = d.terminal_strip("X1", PART).run("24V", bridged=True)
    beside = d.terminal_strip("P1", PART).run("24V", bridged=True)
    with d.group("G", "Group"):
        s, h = d.device("S1", "DEMO-LAMP-24"), d.device("T1", "DEMO-LAMP-24")
        fr.series(s.lamp, fr.parallel(feed, beside), h.lamp, wire=(BU, 0.5))
        back = d.terminal_strip("X4", PART).run("0V", bridged=True)
        fr.series(s.lamp[1], back, wire=(BU, 0.5))
        fr.series(h.lamp[2], back, wire=(BU, 0.5))
    assert _counts(d, d.location("CAB", "Cabinet")) == [(1, 2)]  # one terminal, both sides; the terminal beside it joins the line end


def test_a_run_wired_from_inside_its_unit_and_from_outside_fills_the_external_side_first() -> None:
    assert _boundary_rows(1, outside=1) == [(1, 1)]


@pytest.mark.parametrize(("loads", "rows"), [(8, [(2, 2)] * 2), (12, [(2, 2)] * 3), (10, [(2, 2), (2, 2), (2, 0)])])
def test_two_clamping_units_a_side_put_four_conductors_on_a_terminal(loads: int, rows: list[tuple[int, int]]) -> None:
    assert _rows(loads, part=QUATTRO) == rows


@pytest.mark.parametrize(("part", "rows"), [(PART, [(1, 1), (1, 0)]), (QUATTRO, [(2, 1)])])
def test_a_conductor_placed_by_hand_takes_one_of_the_units_the_fill_counts(part: str, rows: list[tuple[int, int]]) -> None:
    d = fc_design("Fill", location="CAB", date="2026-12-16")
    feed, back = (d.terminal_strip(t, p).run(n, bridged=True) for t, p, n in (("X1", part, "24V"), ("X2", PART, "0V")))
    lamps = [d.device(f"H{n}", "DEMO-LAMP-24").lamp for n in (1, 2, 3)]
    fr.series(feed, lamps[0][1], wire=(BU, 0.5))  # the fill takes terminal 1, internal side
    fr.series(feed[1].outer, lamps[1][1], wire=(BU, 0.5))  # by hand, on the side the fill left
    fr.series(feed, lamps[2][1], wire=(BU, 0.5))
    for lamp in lamps:
        fr.series(lamp[2], back, wire=(BU, 0.5))
    assert _counts(d, d.location("CAB", "Cabinet")) == rows


def test_a_boundary_run_wired_on_one_side_fills_that_sides_units() -> None:
    assert _boundary_rows(part=QUATTRO) == [(2, 0)] * 5


@pytest.mark.parametrize("loads", [4, 10])
def test_the_container_fills_the_units_of_a_boundary_run_from_outside(loads: int) -> None:
    assert _boundary_rows(loads, outside=loads, part=QUATTRO) == [(2, 2)] * (loads // 2)


def test_a_bridge_is_no_wiring_so_the_container_takes_the_terminal_wired_inside() -> None:
    @fr.unit("demo-in", revision=1, interface_version=1, date="2026-12-29", text="x", by="AB")
    def build(u: Any) -> _Io:
        feed = u.terminal_strip("X1", PART).run("24V", 3, bridged=True, interface=True)
        fr.series(feed[3].inner, u.device("H1", "DEMO-LAMP-24").lamp[1], wire=(BU, 0.5))
        return _Io(feed)

    d = fc_design("Fill", location="CAB", date="2026-12-16")
    fr.series(d.add(build, "U1").feed, d.device("H2", "DEMO-LAMP-24").lamp[1], wire=(BU, 0.5))
    assert _counts(d, d.location("CAB", "Cabinet"), unit=True) == [(0, 0), (0, 0), (1, 1)]


def test_an_unstated_boundary_terminal_takes_one_conductor_from_the_container() -> None:
    with pytest.raises(AuthorError, match="has 0 free boundary terminals"):
        _boundary_rows(1, outside=2)


def test_an_inside_conductor_on_the_outer_side_takes_one_of_its_units_from_the_container() -> None:
    with pytest.raises(AuthorError, match="has 0 free boundary terminals"):
        _boundary_rows(0, outside=2, through=1, part=QUATTRO)


def test_a_two_pole_call_from_the_container_sees_the_unit_an_inside_conductor_took() -> None:
    with pytest.raises(AuthorError, match="has 1 free boundary terminals, 2 needed"):
        _boundary_rows(0, through=1, part=QUATTRO, breaker=True)


def test_two_inside_conductors_on_the_outer_side_leave_the_container_no_unit() -> None:
    with pytest.raises(AuthorError, match="has 0 free boundary terminals"):
        _boundary_rows(0, outside=1, through=2, part=QUATTRO)
