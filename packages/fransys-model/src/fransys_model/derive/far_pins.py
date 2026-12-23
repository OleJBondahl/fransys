"""The far port of each conductor at a set of ports (model-0340, the home of `stub_far`'s reach).

One fact for a stub's far end and for the layout's page-free `far_ends`: the `ConductorEnd`s
over every conductor at any `near` port, in `order.stub_far_order` order.
A harness wire's conductor is a pair like any other (R546).
"""

lazy from collections.abc import Iterable, Sequence

from fransys_model.derive.facts.closure import board_nets
from fransys_model.derive.facts.conductor_facts import conductor_ends
from fransys_model.derive.facts.drawn_closure import drawn_groups
from fransys_model.derive.facts.junctions import junction_at, junction_ports
from fransys_model.derive.facts.mates import mate_pairs
from fransys_model.derive.indexes import build_indexes
from fransys_model.derive.order import stub_far_order
from fransys_model.derive.placement_reads import function_ports, port_function
from fransys_model.derive.power import drawn_conductors
from fransys_model.derive.rows_drawn import ConductorEnd, MateEnd
from fransys_model.kernel import DIGEST_CACHE_SIZE, Id, Model, digest_cached
lazy from fransys_model.vocab.core import Function, Terminal

__all__ = ["far_pins", "hangs_on"]


def reach(model: Model, near: Iterable[Id[Terminal]]) -> list[ConductorEnd | MateEnd]:
    """Every conductor end and mate end at any `near` port, lowest far port first; a junction's terminal is its pin (R5986)."""
    by_port, at_pin = build_indexes(model).conductors_by_port, junction_ports(model)
    drawn = drawn_conductors(model)
    found: list[ConductorEnd | MateEnd] = []
    for port in near:
        for held in (port, *at_pin.get(port, ())):
            for conductor in filter(drawn.__contains__, by_port.get(held, ())):
                a, b = conductor_ends(model, conductor)
                if (far := junction_at(model, b if a == held else a)) != port:
                    found.append(ConductorEnd(conductor=conductor, port=port, far=far))
        found += (MateEnd(mate=m, port=port, far=b if a == port else a) for m, a, b in mate_pairs(model) if port in (a, b))
    return stub_far_order(model, found)


@digest_cached(DIGEST_CACHE_SIZE)
def _trace_far(model: Model) -> frozendict[Id[Terminal], tuple[Id[Terminal], ...]]:
    """Each port of a drawn board trace with its other ports: copper joins what no conductor joins (model-0478)."""
    drawn = {frozenset(group) for group in drawn_groups(model)}
    return frozendict({p: tuple(q for q in net if q != p) for net in board_nets(model) if frozenset(net) in drawn for p in net})


def far_pins(model: Model, near: Iterable[Id[Terminal]]) -> tuple[tuple[Id[Terminal], Id[Terminal]], ...]:
    """`(near, far)` for each conductor at a `near` port; the far end is `conductor_ends`'.

    Ordered by `order.stub_far_order`: the far port's printed designation, then the near port's, then the key.
    A bridge is no wire and gives no pair; a port no conductor reaches gives no pair; a conductor between two `near` ports gives two.
    A drawn board trace, one port of each piece no conductor joins, gives a pair to each of its other ports, after the conductors.
    `stub_far` reads `reach`.
    """
    near = tuple(near)
    traces = _trace_far(model)
    return (*((end.port, end.far) for end in reach(model, near)), *((p, f) for p in near for f in traces.get(p, ())))


def hangs_on(model: Model, ports: Sequence[Id[Terminal]]) -> Id[Function] | None:
    """The function a box of `ports` hangs on: all its wired far ends are on it and it has strictly more ports.

    The box's own count is that of its ports' functions, hidden pins included; equal counts never hang (BOX-BY-ITS-PINS).
    """
    hosts = {port_function(model, far) for _, far in far_pins(model, ports)}
    host = next(iter(hosts)) if len(hosts) == 1 else None
    if host is None:
        return None
    own = {p for f in {port_function(model, p) for p in ports} if f is not None for p in function_ports(model, f)}
    return host if len(function_ports(model, host)) > len(own) else None
