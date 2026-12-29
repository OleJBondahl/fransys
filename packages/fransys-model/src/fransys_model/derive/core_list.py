"""The core list: every core of every cable of one reading, then every harness wire (CO1-CO4, model-0214, R6553)."""

lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab.core import Item, Unit

from .cable_cores import cable_rows
from .cable_drawing import wire_harness_subjects
from .core_pairs import core_pair_word, drawn_pairs
from .designation import printed_designation
from .facts.house_settings import word
from .facts.unit_index import item_unit
from .harness import _cable_units, cable_list_rows, cable_list_rows_of
from .harness_wires import harness_wires
from .open_cores import open_core_rows
from .order import in_designation_order
from .rows_cores import CoreListRow
from .texts.core_text import join_words, quantity_text


def _cable_core_rows(model: Model, cable: Id[Item], unit: Id[Unit] | None) -> list[CoreListRow]:
    """The rows of one cable by core number; a spare parked on a pin has it as `end_a`."""
    marks = drawn_pairs(model, cable)
    spare = word(model, "spare")
    rows = [
        CoreListRow(
            cable=row.cable_designation,
            core=row.index,
            colour=row.colour,
            pair=core_pair_word(marks, row.index),
            end_a=row.end_a_designation,
            end_b=row.end_b_designation,
            note="",
        )
        for row in cable_rows(model, cable, unit=unit)
    ]
    rows += [
        CoreListRow(
            cable=row.cable_designation,
            core=row.index,
            colour=row.colour,
            pair=core_pair_word(marks, row.index),
            end_a=row.at_designation,
            end_b="",
            note=spare if row.spare else "",
        )
        for row in open_core_rows(model, cable, unit=unit)
    ]
    return sorted(rows, key=lambda row: row.core or 0)  # a cable's row always has a number


def _wire_core_rows(model: Model, harness: Id[Item]) -> list[CoreListRow]:
    """One row per single wire of `harness`: no core number, no pair; the size stands with the colour."""
    designation = printed_designation(model, harness, unit=item_unit(model, harness))
    return [
        CoreListRow(
            cable=designation,
            core=None,
            colour=join_words(row.colour, quantity_text(row.cross_section_mm2, "mm²")),
            pair="",
            end_a=row.from_,
            end_b=row.to,
            note="",
        )
        for row in harness_wires(model, harness)
    ]


def core_list_rows_of(model: Model, cables: set[Id[Item]], harnesses: tuple[Id[Item], ...] = ()) -> tuple[CoreListRow, ...]:
    """The rows of exactly `cables`, in cable-list order, then of `harnesses`' wires, in designation order."""
    units = _cable_units(model)
    of_cables = tuple(row for listed in cable_list_rows_of(model, cables) for row in _cable_core_rows(model, listed.cable, units[listed.cable]))
    return of_cables + tuple(row for harness in in_designation_order(model, harnesses) for row in _wire_core_rows(model, harness))


def core_list_rows(model: Model, *, unit: Id[Unit] | None = None) -> tuple[CoreListRow, ...]:
    """One `CoreListRow` per core of every cable `cable_list_rows` lists, then one per harness wire.

    Cores sort by number within a cable. The ends are `cable_rows`', `open_core_rows`' and `harness_wires`' texts.

    Args:
        model: The frozen model to read.
        unit: The unit whose own cables and harnesses to list; `None` is the top-level ones.

    Raises:
        SchemaError: `unit` is no unit, or an item has no designation.
    """
    harnesses = tuple(harness for harness in wire_harness_subjects(model) if item_unit(model, harness) == unit)
    return core_list_rows_of(model, {listed.cable for listed in cable_list_rows(model, unit=unit)}, harnesses)
