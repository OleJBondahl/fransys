"""The far port of each conductor at a set of ports (model-0340, the home of `stub_far`'s reach).

One fact for a stub's far end and for the layout's page-free `far_ends`: the `ConductorEnd`s
over every conductor at any `near` port, in `order.stub_far_order` order.
A harness wire's conductor is a pair like any other (R546).
"""

lazy from collections.abc import Iterable

from fransys_model.derive.facts.closure import board_nets
from fransys_model.derive.facts.conductor_facts import conductor_ends
from fransys_model.derive.facts.drawn_closure import drawn_groups
from fransys_model.derive.facts.junctions import junction_at, junction_ports
from fransys_model.derive.indexes import build_indexes
from fransys_model.derive.order import stub_far_order
from fransys_model.derive.power import drawn_conductors
from fransys_model.derive.rows_drawn import ConductorEnd
from fransys_model.kernel import DIGEST_CACHE_SIZE, Id, Model, digest_cached
lazy from fransys_model.vocab.core import Terminal

__all__ = ["far_pins"]


def reach(model: Model, near: Iterable[Id[Terminal]]) -> list[ConductorEnd]:
    """Every conductor end at any `near` port, lowest far port first; a junction's terminal is its pin (R5986)."""
    by_port, at_pin = build_indexes(model).conductors_by_port, junction_ports(model)
    drawn = drawn_conductors(model)
    found: list[ConductorEnd] = []
    for port in near:
        for held in (port, *at_pin.get(port, ())):
            for conductor in filter(drawn.__contains__, by_port.get(held, ())):
                a, b = conductor_ends(model, conductor)
                if (far := junction_at(model, b if a == held else a)) != port:
                    found.append(ConductorEnd(conductor=conductor, port=port, far=far))
    return stub_far_order(model, found)


@digest_cached(DIGEST_CACHE_SIZE)
def _trace_far(model: Model) -> frozendict[Id[Terminal], tuple[Id[Terminal], ...]]:
    """Each port of a drawn board trace with the other ports of its net: a trace is copper (R2626, model-0478)."""
    drawn = {frozenset(group) for group in drawn_groups(model)}
    return frozendict({p: tuple(q for q in net if q != p) for net in board_nets(model) if frozenset(net) in drawn for p in net})


def far_pins(model: Model, near: Iterable[Id[Terminal]]) -> tuple[tuple[Id[Terminal], Id[Terminal]], ...]:
    """`(near, far)` for each conductor at a `near` port; the far end is `conductor_ends`'.

    Ordered by `order.stub_far_order`: the far port's printed designation, then the near port's, then the key.
    A bridge is no wire and gives no pair; a port no conductor reaches gives no pair; a conductor between two `near` ports gives two.
    A drawn board trace, which has no conductor, gives a pair to each other port of its net, after the conductors.
    `stub_far` reads `reach`.
    """
    near = tuple(near)
    traces = _trace_far(model)
    return (*((end.port, end.far) for end in reach(model, near)), *((p, f) for p in near for f in traces.get(p, ())))
