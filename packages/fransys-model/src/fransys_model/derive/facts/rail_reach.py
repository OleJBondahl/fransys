"""The earth potentials, the rail scope and whether two rail groups of a unit are joined."""

from typing import TYPE_CHECKING

from fransys_model.derive.facts.closure import joined_nets, required_groups
from fransys_model.derive.facts.item_of_port import item_of_port
from fransys_model.derive.facts.potentials import rail_potential
from fransys_model.derive.facts.units import in_unit_subtree
from fransys_model.derive.indexes import build_indexes
from fransys_model.kernel import DIGEST_CACHE_SIZE, Id, Model, digest_cached
from fransys_model.vocab.tables import nets, rail_groups
lazy from fransys_model.vocab import Unit

from .net_facts import is_earth_net, net_potential
from .unit_index import item_unit

if TYPE_CHECKING:
    from fransys_model.vocab import RailGroup
    from fransys_model.vocab.core import Port


def earth_potentials(model: Model) -> frozenset[str]:
    """The potentials that are earth: those a net of class `PE` carries (decision model-0085).

    The one place of the rule. Such a rail stands at 0 V to earth in every supply,
    whatever values a supply lists for it.
    """
    potentials = (net_potential(model, net) for net in nets(model) if is_earth_net(model, net))
    return frozenset(name for name in potentials if name is not None)


@digest_cached(DIGEST_CACHE_SIZE)
def rail_scope(model: Model) -> frozenset[tuple[Id[Unit] | None, str]]:
    """The (unit, potential) pairs that flag a rail group; a group with no potential is skipped."""
    return frozenset(
        (item_unit(model, group.terminals[0]), potential)
        for group in rail_groups(model).values()
        if (potential := rail_potential(model, group)) is not None
    )


@digest_cached(DIGEST_CACHE_SIZE)
def _unit_nets(model: Model) -> dict[Id[Unit] | None, dict[Id[Port], tuple[Id[Port], ...]]]:
    """For each unit flagging a rail, each port's net when only the wiring inside that unit's subtree joins."""
    out = {}
    for unit in {unit for unit, _ in rail_scope(model)}:
        inside = (g for g in required_groups(model) if unit is None or all(in_unit_subtree(model, item_of_port(model, p), unit) for p in g))
        out[unit] = {p: net.ports for net in joined_nets(model, inside) for p in net.ports}
    return out


def _first_port(model: Model, group: RailGroup) -> Id[Port] | None:
    """A port of the group's first terminal: where the group meets the unit's wiring."""
    idx = build_indexes(model)
    return next((p for f in idx.functions_by_item.get(group.terminals[0], ()) for p in idx.ports_by_function.get(f, ())), None)


def rails_joined_in_unit(model: Model, first: RailGroup, second: RailGroup) -> bool:
    """Whether wiring inside the unit of `first` joins the two groups' terminals (R3336); a pair across a unit boundary is not joined."""
    nets_in_unit = _unit_nets(model)[item_unit(model, first.terminals[0])]
    return nets_in_unit.get(_first_port(model, first)) == nets_in_unit.get(_first_port(model, second))
