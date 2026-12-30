"""The unit a conductor belongs to: the one home of that fact, read by lists, baselines and harness wires."""

from fransys_model.derive.facts.roles import conductor_role
from fransys_model.derive.facts.unit_index import declared_unit, item_unit
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab.connectivity import Conductor
lazy from fransys_model.vocab.core import Unit


def conductor_unit(model: Model, conductor: Conductor) -> Id[Unit] | None:
    """The unit `conductor` belongs to, or `None`.

    A `core` conductor belongs to its cable item's own unit, never computed from its ends.
    Any other belongs to the unit it was written in (`Conductor.unit`), wherever its ends are.
    """
    if conductor_role(model, conductor.id).core and conductor.carrier is not None:
        return item_unit(model, conductor.carrier)
    return declared_unit(conductor)
