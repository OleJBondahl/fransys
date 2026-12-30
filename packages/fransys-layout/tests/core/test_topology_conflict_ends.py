"""A fan's leg on the node its drivers stand on leaves the fan alone; the rest keeps it (R418).

A card whose own supply pin hangs from the trunk while its inputs drive it holds a driver and a
leg on one y node. The cut takes out only that leg, with its own conductors as cross links (R7523); the
"""

from __future__ import annotations

from dataclasses import replace

import pytest
from options_fixtures import core_options

from fransys_layout.core import PinRef
from fransys_layout.core.cut import _carried
from fransys_layout.core.cut_drawn import homed
from fransys_layout.core.flow_values import Attach, Cell, Column, CrossLink, Fan, FlowGraph, Lane
from fransys_layout.core.topology import ColumnEnv, _split_cycles, _tagged
from fransys_layout.core.topology_fans import LaneDraft
from fransys_layout.core.topology_split import _leaving, _nodes
from fransys_layout.core.values import Facts, Net, RefKind

from .blocks_fixtures import problem_of
from .cut_fixtures import elem

SUPPLY = Attach(None, 0, 0, PinRef("F", "out"), net="n")
INPUT = Attach(None, 0, 0, PinRef("CARD", "in.1"), net="n")
CARD_POWER = Attach(None, 0, 0, PinRef("CARD", "power"), net="n")
SECOND = Attach(None, 0, 0, PinRef("CARD", "in.2"), net="n")
TERMINAL = Attach(None, 0, 0, PinRef("X", "1"), net="n")


type Wires = tuple[tuple[Attach, Attach], ...]
STAY: Wires = ((SUPPLY, TERMINAL), (TERMINAL, INPUT))  # the conductors the trunk keeps


def _split(*legs: Attach, wires: Wires) -> tuple[tuple[Fan, ...], tuple[CrossLink, ...]]:
    fan = Fan("f:n", ("n",), (SUPPLY, INPUT), legs, None, 1, "below")
    options = core_options(flip_turn="R180", driver_first=True, arrow_sides=("E", "W"))
    env = ColumnEnv({}, options, {"n": "f:n"}, set(), {}, {}, ({"F": 0, "CARD": 1}, {"n": 0}))
    problem = replace(problem_of([]), facts=Facts(far_ends=tuple((a.pin, b.pin) for a, b in wires)))
    _, fans, cross = _split_cycles([], env, (fan,), (), problem)
    return fans, cross


def test_the_conflicting_leg_leaves_and_the_rest_keeps_its_fan() -> None:
    fans, cross = _split(CARD_POWER, TERMINAL, wires=(*STAY, (CARD_POWER, SUPPLY)))
    assert [(f.drivers, f.legs) for f in fans] == [((SUPPLY, INPUT), (TERMINAL,))]
    assert cross == (CrossLink("n", (SUPPLY, CARD_POWER)),)


@pytest.mark.parametrize(
    ("wires", "links"),
    [
        (((TERMINAL, CARD_POWER), (CARD_POWER, SECOND)), [{"1", "power", "in.2"}]),  # one chain: one link (KI-739)
        (((SUPPLY, CARD_POWER), (TERMINAL, SECOND)), [{"out", "power"}, {"1", "in.2"}]),  # no conductor joins the two: two links
    ],
)
def test_leaving_legs_are_linked_to_the_pins_their_own_conductors_reach(wires: Wires, links: list[set[str]]) -> None:
    fans, cross = _split(CARD_POWER, SECOND, TERMINAL, wires=(*STAY, *wires))
    assert [(f.drivers, f.legs) for f in fans] == [((SUPPLY, INPUT), (TERMINAL,))]
    assert [{a.pin.pin for a in ln.ends} for ln in cross] == links


def test_a_conductor_on_a_terminals_other_pin_counts_at_the_pin_the_fan_holds() -> None:
    ends = [Attach(None, 0, 0, PinRef("X", p), net="n") for p in "ns"]
    problem = replace(problem_of([replace(elem("X"), nodes=(("n", "s"),))]), facts=Facts(far_ends=((ends[1].pin, SUPPLY.pin),)))
    assert homed(problem, (), [CrossLink("n", (ends[0], SUPPLY))]) == [(ends[0].pin, SUPPLY.pin)]
    assert homed(problem, (), [CrossLink("n", (*ends, SUPPLY))]) == [(ends[1].pin, SUPPLY.pin)]  # both held: each keeps its own


def test_a_hub_a_lane_wire_brings_back_brings_its_other_lane_pin_back_too() -> None:
    hub, stays, leaves = (Attach(None, 0, 0, PinRef(s, "1"), net="n") for s in ("HUB", "A", "B"))
    fan = Fan("f:n", ("n",), (SUPPLY, INPUT), (CARD_POWER, hub, stays, leaves), None, 1, "below")
    wires = frozenset((a.pin, b.pin) for a, b in ((SUPPLY, stays), (CARD_POWER, hub), (CARD_POWER, leaves)))
    lanes = frozenset((a.pin, b.pin) for x in (stays, leaves) for a, b in ((hub, x), (x, hub)))
    assert _leaving(fan, _nodes([]), (wires, frozenset()))[1] == {CARD_POWER.pin, hub.pin, leaves.pin}
    assert _leaving(fan, _nodes([]), (wires, lanes))[1] == {CARD_POWER.pin}


def test_a_conductor_to_the_lower_pin_of_a_lane_wire_counts_at_the_hub_the_link_holds() -> None:
    """A cut net's link takes the hub's end only, so the lamp's one conductor, to the pin under the hub, would leave it with no link (R7523)."""
    hub, under, lost, lamp = (Attach(None, 0, 0, PinRef(s, p), net="n") for s, p in (("H", "s"), ("L", "n"), ("F", "n"), ("E", "n")))
    net = Net("n", tuple(a.pin for a in (hub, under, lost, lamp)), tagged=((hub.pin, lost.pin),))
    facts = Facts(far_ends=((hub.pin, under.pin), (hub.pin, lost.pin), (lamp.pin, under.pin)))
    problem = replace(problem_of([elem(s) for s in "HLFE"]), nets=(net,), facts=facts)
    column = Column("c", (Lane((Cell("H", "R0", "n", "s"), Cell("L", "R0", "n", "s")), 0),), (), (), 0, 0)
    link = CrossLink("n", (hub, lost, lamp))
    out = _tagged((link,), problem, frozenset(homed(problem, (), (link,), (column,))))
    assert [{a.pin.sym for a in ln.ends} for ln in out] == [{"H", "F"}, {"H", "E"}]
    assert [{a.pin.sym for a in ln.ends} for ln in _tagged((link,), problem, frozenset(facts.far_ends))] == [{"H", "F"}]


def test_a_lost_links_conductor_on_the_far_pin_of_a_terminal_under_a_driver_keeps_its_link() -> None:
    """The link holds driver D alone of D over terminal T, so the lamp's one conductor, to T's far pin, is two ties from D (R7523)."""
    driver, lost, lamp = (Attach(None, 0, 0, PinRef(s, p), net="n") for s, p in (("D", "s"), ("F", "n"), ("E", "n")))
    net = Net("n", (driver.pin, lost.pin, lamp.pin, PinRef("T", "n")), tagged=((driver.pin, lost.pin),))
    facts = Facts(far_ends=((driver.pin, PinRef("T", "n")), (driver.pin, lost.pin), (PinRef("T", "s"), lamp.pin)))
    problem = replace(problem_of([replace(elem("T"), nodes=(("n", "s"),)), *(elem(s) for s in "DFE")]), nets=(net,), facts=facts)
    column = Column("c", (Lane((Cell("D", "R0", "n", "s"), Cell("T", "R0", "n", "s")), 0),), (), (), 0, 0)
    link = CrossLink("n", (driver, lost, lamp))
    out = _tagged((link,), problem, frozenset(homed(problem, (), (link,), (column,))))
    assert [{a.pin.sym for a in ln.ends} for ln in out] == [{"D", "F"}, {"D", "E"}]


def test_a_leg_wired_to_the_leg_under_a_terminal_leaves_with_its_link_to_that_terminal() -> None:
    """The fan holds the top pin of terminal T alone of T over leg X, so X's conductor to the leaving leg L is one from T (R7523)."""
    parts = [replace(elem("T"), nodes=(("n", "s"),)), elem("X")]
    top, far, under = (PinRef(*p) for p in ("Tn", "Ts", "Xn"))
    terminal = Attach("c", 0, 0, top, net="n")
    facts = Facts(far_ends=((SUPPLY.pin, top), (far, under), (under, CARD_POWER.pin)))
    problem = replace(problem_of(parts), nets=(Net("n", (top, far, under)),), facts=facts)
    fan = Fan("f:n", ("n",), (SUPPLY, INPUT), (CARD_POWER, terminal), None, 1, "below")
    options = core_options(flip_turn="R180", driver_first=True, arrow_sides=("E", "W"))
    ranks = ({s: i for i, s in enumerate(("F", "CARD", "T", "X"))}, {"n": 0})
    env = ColumnEnv({p.id: p for p in parts}, options, {"n": "f:n"}, set(), {}, dict.fromkeys((top, far, under), "n"), ranks)
    lane = LaneDraft("c", 0, [Cell("T", "R0", "n", "s"), Cell("X", "R0", "n", "s")])
    _, _, cross = _split_cycles([lane], env, (fan,), (), problem)
    assert [{a.pin.sym for a in ln.ends} for ln in cross] == [{"CARD", "T"}]


def test_a_conductor_on_a_terminals_other_pin_has_its_home_on_the_link_that_holds_the_terminal() -> None:
    """The link holds pin n of terminal T and the conductor ends at its pin s; the lamp E stands on the trunk (R7523)."""
    ends = [Attach(None, 0, 0, PinRef(s, "n"), net="n") for s in "TEFG"]
    pair = (PinRef("T", "s"), ends[1].pin)
    problem = replace(problem_of([replace(elem("T"), nodes=(("n", "s"),)), *(elem(s) for s in "EFG")]), facts=Facts(far_ends=(pair,)))
    flow = FlowGraph((), (Fan("f:n", ("n",), (ends[1],), (ends[2], ends[3]), None, 1, "below"),), (CrossLink("n", (ends[0], ends[1])),), (), ())
    assert _carried(flow, dict.fromkeys((*pair, *(a.pin for a in ends)), "n"), problem) == {RefKind.TAG: [pair], RefKind.ARROW: []}
