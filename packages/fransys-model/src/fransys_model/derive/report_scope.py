"""Which unit a record belongs to: the scope tests every list shares.

Direct membership only, never a nested unit's; see design/derive-queries.md.
"""

from fransys_model.derive.facts.item_of_port import item_of_port
from fransys_model.derive.facts.unit_index import item_unit
from fransys_model.vocab.enums import ConductorKind
from fransys_model.vocab.tables import units as units_table
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab.connectivity import Conductor
lazy from fransys_model.vocab.core import Item, Unit

from .lookups import board_set, require, strip_set, unit_chain
from .order import in_designation_order


def _require_unit(model: Model, unit: Id[Unit] | None) -> None:
    """Refuse `unit` if it names no `Unit` of `model`; `None` is always fine."""
    if unit is not None:
        require(units_table(model).get(unit), "unit", unit)


def _item_belongs(model: Model, item_id: Id[Item], unit: Id[Unit]) -> bool:
    """Whether `item_id` is directly a member of `unit`: `item.unit == unit`.

    Direct membership only, never `unit_subtree`: an item of a nested unit belongs to that
    nested unit alone, never to its ancestor.
    """
    return item_unit(model, item_id) == unit


def strips_in(model: Model, unit: Id[Unit] | None) -> frozenset[Id[Item]]:
    """The strips of the model, or of `unit` directly: the unordered scope, so a strip with no designation yet is in it."""
    return frozenset(strip for strip in strip_set(model) if unit is None or _item_belongs(model, strip, unit))


def boards_in(model: Model, unit: Id[Unit] | None) -> frozenset[Id[Item]]:
    """The boards of the model, or of `unit` directly: the unordered scope, as `strips_in`."""
    return frozenset(board for board in board_set(model) if unit is None or _item_belongs(model, board, unit))


def terminal_strips(model: Model) -> tuple[Id[Item], ...]:
    """Every item that at least one `terminal` facet names as its strip, in designation order.

    A terminal's strip is its parent item: `TerminalFacet` carries no strip field of its
    own. Shared by `fransys`'s export enumeration and the
    pdf document contents, so the two never disagree about what a strip is.

    Args:
        model: The model to read.

    Returns:
        Every strip item's id, by natural designation, then id.
    """
    return in_designation_order(model, strips_in(model, None))


def unit_strips(model: Model, unit: Id[Unit]) -> tuple[Id[Item], ...]:
    """The terminal strips `unit` owns directly, in designation order, never a nested unit's."""
    return in_designation_order(model, strips_in(model, unit))


def unit_boards(model: Model, unit: Id[Unit]) -> tuple[Id[Item], ...]:
    """The boards `unit` owns directly, in designation order, never a nested unit's."""
    return in_designation_order(model, boards_in(model, unit))


def _lowest_common_unit(model: Model, a: Id[Unit] | None, b: Id[Unit] | None) -> Id[Unit] | None:
    """The lowest unit whose subtree holds both `a` and `b`; `None` if either is `None`.

    Either end with no unit at all means the conductor belongs to no unit.
    """
    if a is None or b is None:
        return None
    if a == b:
        return a
    chain_b = set(unit_chain(model, b))
    return next((candidate for candidate in unit_chain(model, a) if candidate in chain_b), None)


def _conductor_unit(model: Model, conductor: Conductor) -> Id[Unit] | None:
    """The unit `conductor` belongs to, or `None`.

    A `core` conductor belongs to its cable item's own unit, never computed from its ends.
    Any other belongs to the lowest unit whose subtree holds both ends' items.
    """
    if conductor.kind is ConductorKind.CORE and conductor.carrier is not None:
        return item_unit(model, conductor.carrier)
    a_unit = item_unit(model, item_of_port(model, conductor.a))
    b_unit = item_unit(model, item_of_port(model, conductor.b))
    return _lowest_common_unit(model, a_unit, b_unit)


def _conductor_belongs(model: Model, conductor: Conductor, unit: Id[Unit]) -> bool:
    """Whether `conductor` belongs to `unit`: `_conductor_unit(...) == unit`."""
    return _conductor_unit(model, conductor) == unit
