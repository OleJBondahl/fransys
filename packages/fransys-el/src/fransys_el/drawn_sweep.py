"""The finished-drawing sweep: every finding the drawn netlist and the page geometry give."""

from typing import TYPE_CHECKING

from fransys_model.derive import tag_text
from fransys_model.layout import ItemOrder, layout_of

from .drawing_invariants import drawing_invariant_findings
from .drawn_cables import cable_name_findings
from .drawn_finding import drawn_finding
from .drawn_nets import not_drawn_findings
from .drawn_pairs import dangling_findings, loop_findings
from .drawn_places import places_of
from .drawn_power import power_findings, power_touches
from .drawn_printed import printed_findings
from .drawn_rails import rail_findings
from .drawn_references import reference_findings
from .drawn_shorts import ink_findings, short_findings
from .kit_keys import function_of

if TYPE_CHECKING:
    from collections.abc import Iterator

    from fransys_model.kernel import Finding, Model

    from .drawn_netlist import Netlist
    from .drawn_places import Places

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
        *cable_name_findings(model, net),
        *loop_findings(net),
        *reference_findings(net),
        *dangling_findings(net, places),
        *_order_findings(model, net, places),
    )


def _order_findings(model: Model, net: Netlist, places: Places) -> Iterator[Finding]:
    """ORDER_NOT_DRAWN for each device or function pair no drawing set draws together; membership only (R7210)."""
    hints = layout_of(model, ItemOrder).values()
    if not hints:
        return
    drawn: dict[object, set[object]] = {}
    for page, part in net.pages.items():
        held = drawn.setdefault(places.sets[page], set())
        held.update(function_of(model, net.keys[s.id]) for s in part.drawing.symbols if s.id in net.keys)
    for hint in hints:
        if not any(held.intersection(hint.before) and held.intersection(hint.after) for held in drawn.values()):
            first, then = (tag_text(model, side[0]) for side in (hint.before, hint.after))
            text = f"fr.layout.order cannot draw the circuits of {first} before those of {then}: no drawing set holds both"
            yield drawn_finding("ORDER_NOT_DRAWN", (*hint.before, *hint.after), text)
