"""The MARKING strings of a drawn symbol: `marking.<symbol port>` where the symbol declares it.

layout-0027: a MARKING text exists only where the drawn symbol defines the slot. The text is
`derive.port_marking`. A generic box's markings come from `electrical_symbols.drawn_slots`.
"""

from typing import TYPE_CHECKING

from electrical_symbols import drawn_slots, is_generic_box, marking_slot
from fransys_layout.symbols import library_symbol
from fransys_model.derive import hidden_pins, port_marking

from .drawn_texts import box_rows

if TYPE_CHECKING:
    from electrical_symbols import Library
    from fransys_model.kernel import Model

    from .placement_kit import Pick

__all__ = ["marking_slots"]


def marking_slots(model: Model, pick: Pick, library: Library) -> dict[str, str]:
    """`marking.<symbol port>` to its text, for each port of `pick` whose slot the symbol declares.

    A port the part marks with nothing prints nothing, and a hidden pin (`derive.hidden_pins`) none.
    """
    if is_generic_box(pick.key):
        return drawn_slots(pick.key, box_rows(model, pick))
    declared = {slot.id for slot in library_symbol(library, pick.key, pick.poles).slots}
    found = {}
    hidden = hidden_pins(model)
    for port, name in pick.ports.items():
        if port in hidden:  # a pin the sheets leave off prints no marking
            continue
        slot = marking_slot(name)
        text = port_marking(model, port)
        if slot in declared and text:
            found[slot] = text
    return found
