"""The stage-1 y-cycle instances of CORE-RING (layout-0327) as models, with their solve helper.

Invented demo data only (invariant 6). Where `symbol_kit` has no pick yet (a supply or a
controller box: KIT-FACTS), `box_kit` draws the function as a generic box on its port names.
"""

from dataclasses import replace
from typing import TYPE_CHECKING, Any, cast

import _factory
import fransys as fr
from _bank_case import built_bank
from conventions_fixtures import drawn_options, house
from fransys.colours import BU
from fransys_el import build_fitted, lay_out_drawn, symbol_kit
from fransys_el.placement_kit import Pick

from electrical_symbols import LIBRARY
from fransys_layout.core import solve
from fransys_model.vocab import functions, terminals

if TYPE_CHECKING:
    from fransys_layout.core import CoreLayout
    from fransys_model.kernel import Model

__all__ = ["bank_model", "box_kit", "built", "built_bank", "channels_model", "drawn_supply_model", "score_of", "solved"]

BANK = 4


def built(model, *, generic: bool):
    """One build: the model, kit, core solve, written model, drawings and the options solved with."""
    conventions = house()
    kit = box_kit(model) if generic else symbol_kit(model, LIBRARY)
    kit, (problem, _), sets = build_fitted(model, kit, conventions, LIBRARY)
    chosen = drawn_options(model, kit, problem, conventions)  # the boxes, as `lay_out` passes them
    core = solve(problem, chosen)
    written, _, drawn, _ = lay_out_drawn(model, kit, sets, conventions, LIBRARY)
    return model, kit, core, written, drawn, chosen


def box_kit(model: Model) -> Any:
    """`symbol_kit`, and for a function it has no pick for, a generic box on its port names."""
    kit = dict(symbol_kit(model, LIBRARY))
    named = terminals(model)
    for function in functions(model):
        if function not in kit:
            names = {p: r.name for p, r in named.items() if r.function == function}
            kit[function] = Pick("generic-box", 1, frozendict(names))
    return frozendict(kit)


def score_of(layout: CoreLayout) -> Any:
    """The layout's score, which `solve` always sets."""
    assert layout.score is not None
    return layout.score


def solved(model: Model, *, generic: bool = False, **changes: Any) -> CoreLayout:
    """The core layout of `model`; `generic` also boxes the functions the kit has no pick for."""
    conventions = house()
    kit = box_kit(model) if generic else symbol_kit(model, LIBRARY)
    kit, (problem, _), _ = build_fitted(model, kit, conventions, LIBRARY)
    return solve(problem, replace(drawn_options(model, kit, problem, conventions), **changes))


def drawn_supply_model() -> Model:
    """A supply box with + and - on one edge feeds a coil and a second coil; the loop closes."""
    d = fr.design("demo_parts")
    with d.group("SUP", "Supply"):
        g1 = d.device("G1", None, terminals=("P", "M"), external=True)
    k1, k2 = d.device("K1", "DEMO-RLY-2CO-24"), d.device("K2", "DEMO-RLY-2CO-24")
    with d.group("LOOP", "Supply loop"):
        fr.series(g1.P, k1.coil.A1, wire=(BU, 0.75))
        fr.series(g1.P, k2.coil.A1, wire=(BU, 0.75))
        fr.series(k2.coil.A2, k1.co_1[11], wire=(BU, 0.75))
        fr.series(k1.co_1[14], g1.M, wire=(BU, 0.75))
        fr.series(k1.coil.A2, g1.M, wire=(BU, 0.75))
    return fr.build(d).model


def channels_model(count: int = 2) -> Model:
    """`count` coils, A1 on a feed terminal and A2 on an own channel of an external controller."""
    pins = tuple(f"CH{n:02d}-" for n in range(1, count + 1))
    d = fr.design("demo_parts")
    with d.group("PLC", "Controller"):
        plc = d.device("A1", None, terminals=pins, external=True)
    live = d.terminal_strip("X1", "DEMO-TB-2.5-TWIN", BANK)
    with d.group("B", "Relay bank"):
        relays = []
        for n in range(count):
            relay = d.device(f"K{n + 1}", "DEMO-RLY-2CO-24")
            relays.append(relay)
            feed = live[1 + n % BANK].inner if n < 2 * BANK else relays[n - BANK].coil.A1  # a point takes 2 (R1266): the rest chain pin to pin
            fr.series(feed, relay.coil.A1, wire=(BU, 0.5))
            fr.series(getattr(plc, pins[n]), relay.coil.A2, wire=(BU, 0.5))
    return fr.build(d).model


def bank_model(count: int = 16) -> Model:
    """`count` relays, each in its own function, on one controller, with lamps (the w08 shape); built once per run.

    A caller that catches the build's solves calls `built_bank(count)` itself: the door serves a stored build.
    """
    return cast("fr.BuildResult", _factory.built(builder=("bank", count), make=lambda: built_bank(count))).model
