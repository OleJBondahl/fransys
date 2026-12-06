"""The strings a drawn box carries for symdef to size and mark its symbol (el-0006).

A box has one row per port name, in drawing order: the name and its marking, `derive.port_marking`
(R4657). A contact table's texts are `derive.coil_table_texts`. A plain library symbol has no texts.
"""

from typing import TYPE_CHECKING

from electrical_symbols import default_order, is_generic_box
from fransys_model.derive import port_marking
from fransys_model.kernel import natural_key

if TYPE_CHECKING:
    from fransys_model.kernel import Model

    from .placement_kit import Pick

__all__ = ["box_marks", "box_rows"]


def box_marks(model: Model, pick: Pick) -> dict[str, str]:
    """Each port name of a box pick to its marking, the text the box prints beside the pin."""
    return {name: port_marking(model, port) for port, name in pick.ports.items()}


def box_rows(model: Model, pick: Pick) -> tuple[tuple[str, ...], ...]:
    """A generic box's texts, one `(port name, marking)` per row in drawing order; none for another pick."""
    if not is_generic_box(pick.key):
        return ()
    marks = box_marks(model, pick)
    return tuple((name, marks[name]) for name in default_order(marks, natural_key))
