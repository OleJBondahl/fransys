"""Stage 5 plants: the dealt-lamp ring now places (layout-0285); the cut's row-group gap is xfail.

The ring raise stays as stage 5's guard, tested on a hand-built cyclic flow.
"""

from __future__ import annotations

from dataclasses import replace

import pytest
from options_fixtures import core_options

from fransys_layout.core import CoreError, Facts, Hints, PlacementProblem
from fransys_layout.core.flow_values import Fan, FlowGraph
from fransys_layout.core.place import place_pages
from fransys_layout.core.place_y import YCycleError

from .conftest import MARKERS
from .cut_fixtures import AREA, elem, net
from .pipeline_fixtures import cut_of


def lamp_ring() -> PlacementProblem:
    """The t01 ring: lamp, a, b, c and d in a loop, and a source s joining b and c in a fan."""
    syms = tuple(elem(i, 60) for i in ("lamp", "a", "b", "c", "d", "s"))
    nets = (
        net("n1", "lamp.s", "a.n"),
        net("n2", "a.s", "b.n"),
        net("n3", "b.s", "s.s", "c.n"),
        net("n4", "c.s", "d.n"),
        net("n5", "d.s", "lamp.n"),
    )
    return PlacementProblem(AREA, syms, nets, facts=Facts(far_ends=()))


def test_a_symbol_dealt_into_two_lanes_of_one_column_is_placed() -> None:
    """The lamp heads one lane and foots the other: stage 1 takes the ring's fan net out (0285)."""
    prob = lamp_ring()
    assert place_pages(
        cut_of(prob),
        prob,
        core_options(),
    ).pages


def ring_fan(flow: FlowGraph) -> Fan:
    """The fan stage 1 took out of the ring, put back: its two drivers above its one leg."""
    (link,) = flow.cross_links
    *drivers, leg = link.ends
    return Fan("f:n3", (link.net,), tuple(drivers), (leg,), None, 1, "above")


def test_the_ring_raises_the_named_error_with_the_column_and_the_fix() -> None:
    """Stage 5 keeps the raise (designer 2026-10-16): a hand-built cyclic flow still names it."""
    prob = lamp_ring()
    cut = cut_of(prob)
    ring = replace(cut.flow, fans=(ring_fan(cut.flow),), cross_links=())
    with pytest.raises(YCycleError, match=r"^cyclic y constraints through symbols .*") as caught:
        place_pages(
            replace(cut, flow=ring),
            prob,
            core_options(),
        )
    assert isinstance(caught.value, CoreError)
    named = str(caught.value).split("through symbols ")[1].split(":")[0].split(", ")
    assert named == ["a", "b", "c", "d", "lamp"]


@pytest.mark.rule("ALIGN-PARALLEL")
def test_a_row_group_the_cut_spread_over_two_rows_is_not_dropped() -> None:
    """The cut plant's circuit (a row group of three beside a wide column): R1 levels per page row.

    Corpus w02 and w06 drop nothing now (ALIGN-PARALLEL, split by page row).
    """
    members = [replace(elem(f"r{i}", 300), row_group="R1") for i in (1, 2, 3)]
    syms = [elem("x0", 500, 32, "G0"), elem("x1", 500, 32, "G0"), *members]
    syms += [elem(f"s{i}", 300, 32, "G1") for i in (1, 2, 3)]
    nets = [net("x", "x0.s", "x1.n")]
    nets += [net(f"m{i}", f"r{i}.s", f"s{i}.n") for i in (1, 2, 3)]
    prob = PlacementProblem(
        AREA,
        tuple(syms),
        tuple(nets),
        hints=Hints(group_order=("G0", "G1")),
        facts=Facts(far_ends=()),
    )
    found = place_pages(
        cut_of(prob),
        prob,
        core_options(),
    ).findings
    assert [f for f in found if f.code == "ALIGN_DROPPED"] == []


@pytest.mark.rule("ALIGN-PARALLEL")
def test_a_one_cell_column_of_a_row_group_levels_at_its_head_only() -> None:
    """A taller column beside two one-cell columns of its row group: the one-cell ones are in the head line only, so nothing is dropped (R5882)."""
    tall = [replace(elem(n, 300), row_group="R1") for n in ("a1", "a3")]
    ones = [replace(elem(f"r{i}", 300), row_group="R1") for i in (2, 3)]
    syms = [*tall, elem("m", 300), *ones]
    nets = [net("n1", "a1.s", "m.n"), net("n2", "m.s", "a3.n")]
    prob = PlacementProblem(AREA, tuple(syms), tuple(nets), facts=Facts(far_ends=()))
    found = place_pages(cut_of(prob), prob, core_options()).findings
    assert [f for f in found if f.code == "ALIGN_DROPPED"] == []


@pytest.mark.rule("ALIGN-PARALLEL")
def test_the_parts_of_a_parallel_and_a_row_of_circuits_start_at_one_top_line() -> None:
    """Legs of one source that differ in depth, and circuits that differ in height and length: each set shares one top line."""
    fan = [elem(i) for i in ("s", "a", "b", "c", "a2", "c2")]
    fan_nets = [net("n", "s.s", "a.n", "b.n", "c.n"), net("m", "a.s", "a2.n"), net("k", "c.s", "c2.n")]
    row = [elem("r1", 16, 32), elem("r2", 16, 96), elem("r3", 16, 64), elem("t2")]
    for syms, nets, heads, above in ((fan, fan_nets, ("a", "b", "c"), "s"), (row, [net("n", "r2.s", "t2.n")], ("r1", "r2", "r3"), None)):
        prob = PlacementProblem(AREA, tuple(syms), tuple(nets), facts=Facts(far_ends=()))
        placed = {p.sym: p.body for pg in place_pages(cut_of(prob), prob, core_options(marker_boxes=MARKERS)).pages for p in pg.placed}
        (top,) = {placed[h].y for h in heads}
        assert above is None or placed[above].y + placed[above].h < top
