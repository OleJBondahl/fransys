"""BOX-BY-ITS-PINS: where a box stands (`topology_stand.box_stands`)."""

from dataclasses import replace

from options_fixtures import core_options

from fransys_layout.core.topology_stand import box_stands
from fransys_layout.core.values import Size

from .blocks_fixtures import box_sym
from .conftest import MARKERS
from .flow_builders import net, problem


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
