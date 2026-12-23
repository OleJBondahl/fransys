"""G06-WIRES: the guard moves a fixed wire off a pin tip it would pass without a dot; a tip of the wire's own net it passes with one."""

from __future__ import annotations

from dataclasses import replace

from fransys_layout.core import Box, PinRef
from fransys_layout.core.occupancy import Occupancy
from fransys_layout.core.outputs import PinXY, Placed, Wire
from fransys_layout.core.route_env import Drawn
from fransys_layout.core.route_guard import guard

from .route_fixtures import link_env

RUN = Wire("n", 1, ((496, 112), (600, 112)), "straight")


def _guarded(*own: str) -> Wire:
    """The run past the pin of symbol T, whose body lies below the run; `own` names the symbols of the run's net."""
    body = Box(544, 112, 16, 16)
    env = replace(link_env({}, {}), placed={"T": Placed("T", 1, 544, 112, "R0", body, body, (PinXY("p", 544, 112),))})
    env = replace(env, net_pins={"n": tuple(PinRef(s, "p") for s in own)}, sides={("T", "p", "R0"): "N"})
    grid = Occupancy(100, 40, 8)
    grid.mark_box(body)
    return guard(env, grid, Drawn(wires=(RUN,))).wires[0]


def test_a_fixed_wire_leaves_the_pin_tip_of_another_net() -> None:
    wire = _guarded()
    assert wire.kind == "routed"
    assert (544, 112) not in wire.points
    assert (wire.points[0], wire.points[-1]) == (RUN.points[0], RUN.points[-1])


def test_a_fixed_wire_passes_a_pin_of_its_own_net() -> None:
    assert _guarded("T") == RUN
