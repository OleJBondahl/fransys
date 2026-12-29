"""Validator: declared nets vs the physical closure (design/connectivity.md)."""

from typing import TYPE_CHECKING, Final

from fransys_model.derive.facts.closure import board_of_ports, net_of
from fransys_model.derive.facts.net_crossings import net_crossings
from fransys_model.derive.facts.net_facts import is_earth_net
from fransys_model.kernel import Finding
from fransys_model.vocab.codes import finding
from fransys_model.vocab.finding_ref import ref
from fransys_model.vocab.tables import nodes
lazy from fransys_model.kernel import findings_sorted

if TYPE_CHECKING:
    from fransys_model.kernel import Model
    from fransys_model.vocab.connectivity import Node

NODE_UNREALISED: Final[str] = "NODE_UNREALISED"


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


def check_connectivity(model: Model) -> tuple[Finding, ...]:
    """Compare every declared `Node` against the physical closure; connectivity.md lists findings.

    Findings come back sorted by `(code, subjects, message)`.
    """
    return findings_sorted(_unrealised(model))
