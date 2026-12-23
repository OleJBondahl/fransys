"""R6524: a wire that can never stand, through a body with no way, does not block another net's wire in the guard."""

from dataclasses import replace

from fransys_layout.core import Box
from fransys_layout.core.clearance import Keep, KeepKind
from fransys_layout.core.occupancy import Occupancy
from fransys_layout.core.outputs import Wire
from fransys_layout.core.route_env import Drawn
from fransys_layout.core.route_guard import guard

from .route_fixtures import link_env


def test_a_wire_that_can_never_stand_blocks_no_other_net() -> None:
    body = Keep("", Box(96, 96, 32, 32), KeepKind.BODY, "x")
    env = replace(link_env({}, {}), obstacles=(body,))
    hopeless = Wire("a", 1, ((112, 40), (112, 112)), "straight")  # ends inside the body
    beside = Wire("b", 1, ((112, 56), (112, 72)), "straight")  # on the hopeless wire's run
    drawn = guard(env, Occupancy(100, 100, 8), Drawn(wires=(beside, hopeless)))
    assert [f.subject for f in drawn.findings] == ["a"]
