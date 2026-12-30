"""A harness's wires beside its cables (`harness_cables`' sibling)."""

from fransys_model.vocab.tables import conductors, items
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab.core import Item, Unit

from .facts.unit_index import item_unit
from .lookups import require
from .wire_harness import harness_of_wire
from .wire_list import _all_wire_rows, wire_end_parts
lazy from .rows import WireRow


def harness_wires(model: Model, harness: Id[Item]) -> tuple[WireRow, ...]:
    """One `WireRow` per wire whose ends sit on the plugs of `harness`, sorted by `(from_, to, conductor)`.

    The connection table's own rows, in the harness's unit; a wire on no harness, or on two, is left out.
    """
    require(items(model).get(harness), "item", harness)
    return tuple(row for row in _all_wire_rows(model, item_unit(model, harness), None) if harness_of_wire(model, row.conductor) == harness)


def harness_wire_ends(model: Model, harness: Id[Item], unit: Id[Unit] | None) -> tuple[tuple[WireRow, tuple[str, str], tuple[str, str]], ...]:
    """Each of `harness_wires`' rows with its `from_` and `to` as device and `:pin`, read in `unit`'s reading."""
    wires = conductors(model)
    return tuple((row, *wire_end_parts(model, wires[row.conductor], unit, None)) for row in harness_wires(model, harness))
