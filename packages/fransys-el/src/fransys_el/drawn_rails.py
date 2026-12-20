"""RAIL_IDENTITY_SHARED over the drawn power symbols (G08-POWER, R3 second half, R1955).

Two unbonded nets that print one rail identity in one cabinet are one drawn piece the model keeps apart. The identity is the
cabinet plus the printed potential, flagged rail or none.
"""

from collections import defaultdict
from typing import TYPE_CHECKING

from fransys_model.derive import unit_label

from .drawn_finding import drawn_finding
from .drawn_power import symbol_classes

if TYPE_CHECKING:
    from fransys_model.kernel import Finding, Id, Model
    from fransys_model.vocab import Terminal

    from .drawn_netlist import Netlist
    from .drawn_power import RailClass

__all__ = ["rail_findings", "rail_groups"]

_ROOT = "the design root"
_FIX = "bond the nets, or give the rails or nets different names"


def rail_groups(net: Netlist, model: Model) -> dict[RailClass, dict[str, Id[Terminal]]]:
    """Each identity (class in one cabinet) that two unbonded nets print, with its nets and one port of each."""
    nets: dict[RailClass, dict[str, Id[Terminal]]] = defaultdict(dict)
    for port, joined, inked in symbol_classes(net, model):
        if inked:
            nets[joined].setdefault(net.net(port), net.ids[port])
    return {joined: held for joined, held in nets.items() if len(held) > 1}


def rail_findings(net: Netlist, model: Model) -> tuple[Finding, ...]:
    """RAIL_IDENTITY_SHARED per identity that two unbonded nets print; the message names its remedy."""
    return tuple(
        drawn_finding(
            "RAIL_IDENTITY_SHARED",
            tuple(held.values()),
            f"{_ROOT if joined[0] is None else unit_label(model, joined[0])} prints one rail identity for {len(held)} unbonded nets: {_FIX}",
        )
        for joined, held in rail_groups(net, model).items()
    )
