"""Validator: declared nets vs the physical closure (design/connectivity.md)."""

from typing import TYPE_CHECKING, Final

from fransys_model.derive.facts.closure import board_of_ports, net_of, physical_nets
from fransys_model.derive.facts.net_crossings import net_crossings
from fransys_model.derive.facts.net_facts import declared_nets_of, is_earth_net
from fransys_model.derive.facts.potentials import physical_potentials
from fransys_model.kernel import Finding, natural_join
from fransys_model.vocab.codes import finding
from fransys_model.vocab.finding_ref import ref
from fransys_model.vocab.tables import nodes
lazy from fransys_model.kernel import findings_sorted

if TYPE_CHECKING:
    from fransys_model.kernel import Id, Model
    from fransys_model.vocab.connectivity import Node

NODE_UNREALISED: Final[str] = "NODE_UNREALISED"
NODE_SHORTED: Final[str] = "NODE_SHORTED"
NODE_POTENTIAL_CONFLICT: Final[str] = "NODE_POTENTIAL_CONFLICT"


def _label(net: Node) -> str:
    """What a person calls a net: its name if it has one, else its reference."""
    return net.name if net.name is not None else ref(net)


def _unrealised(model: Model) -> list[Finding]:
    found = []
    for net in nodes(model).values():
        if is_earth_net(model, net.id) or net.id in net_crossings(model):
            continue
        pieces = {net_of(model, port) for port in net.ports}
        if len(pieces) > 1 and board_of_ports(model, net.ports) is None:
            message = f"net {_label(net)} falls into {len(pieces)} physical nets"
            found.append(finding(NODE_UNREALISED, (net.id,), message))
    return found


def _one_intent(model: Model, declared: set[Id[Node]]) -> bool:
    """Whether every declared net is named, and all share one name (model-0156)."""
    names = {nodes(model)[net].name for net in declared}
    return len(names) == 1 and None not in names


def _shorting_nets(model: Model, declared: set[Id[Node]]) -> set[Id[Node]]:
    """The declared nets that count for a short: not an earth net, and a crossing net drops its unnamed neighbours.

    A bond to PE joins no two nets in a short (R5570). A net across a unit boundary has its own
    finding (layout-0322); two differently named nets that meet are a short, boundary or not.
    """
    live = {net for net in declared if not is_earth_net(model, net)}
    if not net_crossings(model).keys() & live:
        return live
    return {net for net in live if nodes(model)[net].name is not None}


def _per_physical_net(model: Model) -> list[Finding]:
    found = []
    for physical in physical_nets(model):
        declared = {net for port in physical.ports for net in declared_nets_of(model, port)}
        if len(declared) <= 1:
            continue
        shorting = _shorting_nets(model, declared)
        if len(shorting) > 1 and not _one_intent(model, shorting):
            names = natural_join(_label(nodes(model)[net]) for net in shorting)
            message = f"one physical net joins the declared nets {names}"
            found.append(finding(NODE_SHORTED, shorting, message))
        by_potential = physical_potentials(model, physical)
        if len(by_potential) > 1:
            message = f"one physical net joins the rails {natural_join(by_potential)}"
            rails = (net for ids in by_potential.values() for net in ids)
            found.append(finding(NODE_POTENTIAL_CONFLICT, rails, message))
    return found


def check_connectivity(model: Model) -> tuple[Finding, ...]:
    """Compare every declared `Node` against the physical closure; connectivity.md lists findings.

    Findings come back sorted by `(code, subjects, message)`.
    """
    return findings_sorted(
        [
            *_unrealised(model),
            *_per_physical_net(model),
        ]
    )
