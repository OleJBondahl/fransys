"""The designation list: one row per item, terminals included, by printed designation."""

from fransys_model.vocab.tables import items
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab.core import Unit

from .designation import is_own_unit_root, printed_designation, reference_designation
from .designation_label import takes_parents_designation
from .facts.junctions import junction_pins
from .lookups import item_description
from .order import natural_key
from .order_ladder import ladder_key
from .report_scope import _item_belongs, _require_unit
from .rows import DesignationRow


def designation_list(model: Model, *, unit: Id[Unit] | None = None, design: bool = False) -> tuple[DesignationRow, ...]:
    """One `DesignationRow` per `Item`, terminals included, sorted by `(designation, description, authoring key)`.

    `designation` is `printed_designation`; `reference` is `reference_designation`, empty with `design`; an accessory has no row.

    Args:
        model: The frozen model to read.
        unit: Keep only rows of this unit, keyword-only; its sole root has no row.
        design: True for a unit design set, keyword-only.

    Returns:
        One `DesignationRow` per item, sorted by `(designation, description, authoring key)`.

    Raises:
        SchemaError: an item has no designation, or `unit` names no unit of `model`.
    """
    _require_unit(model, unit)
    rows = [
        DesignationRow(
            item=item.id,
            designation=printed_designation(model, item.id, unit=unit),
            reference="" if design else reference_designation(model, item.id, unit=unit),
            description=item_description(model, item.id),
        )
        for item in items(model).values()
        if (unit is None or _item_belongs(model, item.id, unit))
        and not takes_parents_designation(model, item.id)
        and item.id not in junction_pins(model)  # a junction is no part: it has no row (R5986)
        and not is_own_unit_root(model, item.id, unit)
    ]
    # a harness and its cable print one designation: the printed text breaks the tie, the authoring key last
    return tuple(sorted(rows, key=lambda row: (natural_key(row.designation), row.description, ladder_key(model, row.item))))
