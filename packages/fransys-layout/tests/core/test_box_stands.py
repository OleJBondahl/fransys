"""BOX-BY-ITS-PINS: where a box stands (`topology_stand.box_stands`)."""

from dataclasses import replace

from options_fixtures import core_options

from fransys_layout.core.solve import _first_round, overfull_boxes
from fransys_layout.core.topology_stand import box_stands, settled
from fransys_layout.core.values import Box, OutlineRoom, PinRef, Size
from fransys_layout.core.where_wired import opening

from .blocks_fixtures import box_sym
from .conftest import MARKERS
from .flow_builders import elem, net, problem


def _wired(pairs: tuple[tuple[int, int], ...] = ((1, 1), (2, 2)), *, north: int = 0):
    """Box B (pins on S, `north` of them on N) wired to host H (all on N), box pin to host pin by `pairs`."""
    syms = [box_sym("B", None, 2, north=north), box_sym("H", None, 8, north=8)]
    made = problem(syms, [net(f"n{a}", f"B.p{a}", f"H.p{h}") for a, h in pairs])
    return replace(made, facts=replace(made.facts, hangs=(("B", "H"),)))


def _stand(prob):
    stands = box_stands(prob, {s.id: s for s in prob.symbols}, core_options(marker_boxes=MARKERS), [s.id for s in prob.symbols])
    return {s.box: s for s in stands}["B"]


def test_a_box_wired_in_marking_order_from_the_other_edge_stands_over_its_host() -> None:
    stand = _stand(_wired())
    assert (stand.kind, stand.host, stand.over, stand.wires) == ("on-pins", "H", True, (("p1", "p1"), ("p2", "p2")))


def test_a_box_that_cannot_stand_on_its_pins_is_a_card() -> None:
    """Mixed edges, crossed pin order, too wide and no hang fact are cards."""
    base = _wired()
    facts = base.facts
    cards = [
        _wired(north=1),
        _wired(((1, 2), (2, 1))),
        replace(base, area=Size(32, 800)),
        replace(base, facts=replace(facts, hangs=())),
    ]
    assert [_stand(p).kind for p in cards] == ["card"] * len(cards)


def _touched(area: Size | None = None):
    """Box B meets host H's mating edge at pins p1 and p2; H's pins stand for their own mating face."""
    base = _wired()
    host = base.symbols[1]
    host = replace(host, pins=tuple(replace(p, mating=p.id) for p in host.pins))
    pairs = tuple((PinRef("B", f"p{n}"), PinRef("H", f"p{n}")) for n in (1, 2))
    made = replace(base, symbols=(base.symbols[0], host), facts=replace(base.facts, touching=pairs))
    return replace(made, area=area or made.area), pairs


def test_a_touching_pair_has_no_conductor_left_to_draw() -> None:
    prob, pairs = _touched()
    made = settled(prob, core_options(marker_boxes=MARKERS))
    assert (made.facts.touching, made.facts.far_ends) == (pairs, ())
    assert not {a for n in made.nets for a in n.pins} & {a for a, _ in pairs}


def test_a_touching_pair_too_wide_for_its_page_keeps_its_conductors() -> None:
    prob, _ = _touched(Size(32, 800))
    made = settled(prob, core_options(marker_boxes=MARKERS))
    assert (made.facts.touching, made.facts.far_ends, made.nets) == ((), prob.facts.far_ends, prob.nets)


def test_a_touching_pair_whose_frame_passes_the_page_splits_as_one() -> None:
    options = core_options(marker_boxes=MARKERS, outline=OutlineRoom(32, Box(0, 0, 80, 8), Size(8, 8)))
    prob, _ = _touched(Size(200, 800))
    framed = replace(prob, hints=replace(prob.hints, frames=(("u", frozenset({"H"})),)))
    assert (overfull_boxes(prob, options), overfull_boxes(framed, options)) == (frozenset(), {"B", "H"})


def test_a_too_wide_row_that_holds_no_touching_run_takes_the_rounds_it_took_before() -> None:
    """The tighter round opens only for a run of touching pairs, not for another row past the page (PLUGS-IN-ONE-ROW)."""
    options = core_options(marker_boxes=MARKERS)
    prob, _ = _touched()
    made = settled(replace(prob, symbols=(*prob.symbols, elem("wide", 1400))), options)
    _, _, placement, _, after = _first_round(opening(made, options, None), options, None)
    assert ("WIDER_THAN_PAGE" in {f.code for f in placement.findings}, after.tight) == (True, 0)
