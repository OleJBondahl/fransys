"""The finished-drawing sweep: every finding the drawn netlist and the page geometry give."""

from typing import TYPE_CHECKING

from .drawing_invariants import drawing_invariant_findings
from .drawn_nets import not_drawn_findings
from .drawn_pairs import dangling_findings, loop_findings
from .drawn_places import places_of
from .drawn_power import power_findings, power_touches
from .drawn_printed import printed_findings
from .drawn_rails import rail_findings
from .drawn_references import reference_findings
from .drawn_shorts import ink_findings, short_findings

if TYPE_CHECKING:
    from fransys_model.kernel import Finding, Model

    from .drawn_netlist import Netlist

__all__ = ["drawing_sweep"]


def drawing_sweep(model: Model, net: Netlist) -> tuple[Finding, ...]:
    """The findings of the drawn netlist `net`: geometry, shorts, joins, loops and markers."""
    places = places_of(model, net)
    return (
        *drawing_invariant_findings(net, places),
        *not_drawn_findings(model, net),
        *short_findings(net, model, places),
        *ink_findings(net, places),
        *power_findings(net, model),
        *power_touches(net, model, places),
        *rail_findings(net, model),
        *printed_findings(model, net),
        *loop_findings(net),
        *reference_findings(net),
        *dangling_findings(net, places),
    )
