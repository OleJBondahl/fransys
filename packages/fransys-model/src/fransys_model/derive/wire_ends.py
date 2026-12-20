"""The fixed order of a wire's two ends: one home for the wire label and the wire row."""

from typing import TYPE_CHECKING

from fransys_model.derive.order import ladder_key

if TYPE_CHECKING:
    from fransys_model.kernel import Id, Model
    from fransys_model.vocab import Terminal


def ordered_wire_ends(model: Model, a: Id[Terminal], b: Id[Terminal]) -> tuple[Id[Terminal], Id[Terminal]]:
    """The two ends in one fixed order, never the authored one: the ladder's, the lower designation first."""
    first, second = sorted((a, b), key=lambda port: ladder_key(model, port))
    return first, second
