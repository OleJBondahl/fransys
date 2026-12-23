"""A drawn pair both of whose fan pins a loss names is withheld: the two pins get references, never a wire too (ARROW-ON-WIRE)."""

from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any

from fransys_layout.core.outputs import Refused
from fransys_layout.core.route_env import lost_key
from fransys_layout.core.route_loop import plan_of
from fransys_layout.core.route_trunk import _lost_taps
from fransys_layout.core.values import PinRef

M, P, Q, N = (PinRef(s, "p") for s in ("m", "p", "q", "n"))


@dataclass(frozen=True)
class _Spec:
    drawn: frozenset[tuple[PinRef, PinRef]]
    reference_plan: tuple[object, ...] = ()
    unjoined: tuple[object, ...] = ()
    pages: tuple[object, ...] = ()


@dataclass(frozen=True)
class _Cut:
    flow: SimpleNamespace
    spec: _Spec


def _plan(cut_wires, conductors, losses):
    """`plan_of` on one fan of the four pins: `cut_wires` are drawn, `conductors` join pins, `losses` found no route."""
    fan = SimpleNamespace(id="n", bundled=False, attached=[SimpleNamespace(pin=p, pole=0) for p in (M, P, Q, N)])
    drawn = frozenset({*cut_wires, *((b, a) for a, b in cut_wires)})
    cut: Any = _Cut(SimpleNamespace(fans=[fan], columns=[]), _Spec(drawn))
    problem: Any = SimpleNamespace(symbols=[], facts=SimpleNamespace(far_ends=[*conductors, *((b, a) for a, b in conductors)]))
    placement: Any = SimpleNamespace(pages=[SimpleNamespace(page=1, placed=[SimpleNamespace(sym=p.sym) for p in (M, P, Q, N)])])
    return plan_of(cut, placement, problem, {lost_key("n", ends): Refused("n", ends) for ends in losses})


def test_a_wire_between_two_pins_that_both_get_a_reference_is_not_laid() -> None:
    plan = _plan([(P, Q)], [(M, P), (P, Q), (Q, N)], [(M, P), (Q, N)])
    assert {P, Q} <= {e.pin for r in plan.refs for e in r.ends}
    assert lost_key("n", (P, Q)) in plan.lost


def test_a_withheld_wire_takes_no_drop_from_its_pin_that_is_not_lost() -> None:
    plan = _plan([(P, Q), (Q, N)], [(M, P), (P, Q), (Q, N)], [(M, P)])
    env: Any = SimpleNamespace(lost=plan.lost, carried=frozenset(), net_of={})
    assert lost_key("n", (P, Q)) in plan.lost
    assert _lost_taps(env) == {("n", M), ("n", P)}
