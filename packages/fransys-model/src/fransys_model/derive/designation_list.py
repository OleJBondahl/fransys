"""The designation list: one row per item, terminals included, by printed designation."""

lazy from collections.abc import Iterable

from fransys_model.vocab.tables import items
lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab.core import Item, Unit

from .designation import is_own_unit_root, location_node_designation, printed_designation, reference_designation, unit_location
from .designation_label import takes_parents_designation
from .document_subject import unit_label
from .facts.junctions import junction_pins
from .instance_tag import instance_name, instance_tags
from .lookups import item_description
from .order import natural_key, units_in_order
from .order_ladder import ladder_key
from .report_scope import _item_belongs, _require_unit
from .rows import DesignationRow


def designation_list(model: Model, *, unit: Id[Unit] | None = None, design: bool = False) -> tuple[DesignationRow, ...]:
    """One `DesignationRow` per `Item`, terminals included, sorted by `(designation, description, authoring key)`.

    `designation` is `printed_designation`; `reference` is `reference_designation`, empty with `design`; an accessory has no row.

    Args:
        model: The frozen model to read.
        unit: Keep only rows of this unit, keyword-only; its sole root has no row if no unit nests in it.
        design: True for a unit design set, keyword-only.

    Returns:
        One `DesignationRow` per item, sorted by `(designation, description, authoring key)`.

    Raises:
        SchemaError: an item has no designation, or `unit` names no unit of `model`.
    """
    return listed_rows(model, unit=unit, design=design)


def listed_rows(model: Model, *, unit: Id[Unit] | None, design: bool = False, boxes: Iterable[Id[Unit]] = ()) -> tuple[DesignationRow, ...]:
    """`designation_list`'s rows, and one row for each unit of `boxes`: a unit left out is one item (R7434)."""
    _require_unit(model, unit)
    rows: list[tuple[Id[Item] | None, DesignationRow]] = [
        (
            item.id,
            DesignationRow(
                item=item.id,
                designation=printed_designation(model, item.id, unit=unit),
                reference="" if design else reference_designation(model, item.id, unit=unit),
                description=item_description(model, item.id),
            ),
        )
        for item in items(model).values()
        if (unit is None or _item_belongs(model, item.id, unit))
        and not takes_parents_designation(model, item.id)
        and item.id not in junction_pins(model)  # a junction is no part: it has no row (R5986)
        and not is_own_unit_root(model, item.id, unit)
    ]
    rows += [(None, _unit_row(model, box)) for box in units_in_order(model, boxes)]
    # a harness and its cable print one designation: the printed text breaks the tie, the authoring key last; units stay as added
    ordered = sorted(
        rows,
        key=lambda pair: (
            natural_key(pair[1].designation),
            pair[1].description,
            (1, None) if pair[0] is None else (0, ladder_key(model, pair[0])),
        ),
    )
    return tuple(row for _, row in ordered)


def _unit_row(model: Model, unit: Id[Unit]) -> DesignationRow:
    designation = instance_name(instance_tags(model, unit, None))
    node = unit_location(model, unit)
    place = "" if node is None else location_node_designation(model, node)
    return DesignationRow(item=None, designation=designation, reference=place + designation, description=unit_label(model, unit))
