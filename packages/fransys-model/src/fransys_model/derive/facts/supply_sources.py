"""The supplies that declare each potential."""

from typing import TYPE_CHECKING

from fransys_model.vocab.tables import supply_systems

if TYPE_CHECKING:
    from fransys_model.kernel import Model
    from fransys_model.vocab.supply_system import SupplySystem


def supplies_by_potential(model: Model) -> dict[str, tuple[SupplySystem, ...]]:
    """The supplies that have a rail at each potential, in id order."""
    by_potential: dict[str, list[SupplySystem]] = {}
    for supply in supply_systems(model).values():
        for potential in supply.rails:
            by_potential.setdefault(potential, []).append(supply)
    return {potential: tuple(found) for potential, found in by_potential.items()}
