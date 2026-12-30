"""A net cut twice: the page between holds no pin of it, so it gets no end there (layout-0292 d)."""

from __future__ import annotations

from options_fixtures import core_options

from fransys_layout.core import Facts, PinRef, PlacementProblem
from fransys_layout.core.values import RefKind

from .conftest import MARKERS, NO_MARKERS
from .cut_fixtures import AREA, elem, net, side
from .text_fixtures import marked_of, plan_of


def _net_across_three_pages() -> PlacementProblem:
    """Net k joins y (page 1) and z (page 3); x between them on page 2 holds no pin of it."""
    syms = (side("y", 700, 500), side("x", 700, 500), elem("z", 700, 500))
    return PlacementProblem(
        AREA,
        syms,
        (net("k", "y.e", "z.n"), net("m", "x.e", "z.s")),
        facts=Facts(far_ends=((PinRef("y", "e"), PinRef("z", "n")), (PinRef("x", "e"), PinRef("z", "s")))),  # a tag pair is one conductor (R6557)
    )


def test_a_net_cut_twice_links_the_pages_on_either_side_of_the_one_without_a_pin() -> None:
    plan = plan_of(
        _net_across_three_pages(),
        core_options(marker_boxes=NO_MARKERS),
    )
    (tag,) = (r for r in plan.spec.reference_plan if r.net == "k" and r.kind is RefKind.TAG)
    assert [e.page for e in tag.ends] == [1, 3]
    markers = marked_of(
        _net_across_three_pages(),
        core_options(
            marker_boxes=MARKERS,
        ),
    )
    assert [m.page for m in markers if m.net == "k"] == [1, 3]
