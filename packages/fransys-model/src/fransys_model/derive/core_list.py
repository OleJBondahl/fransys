"""The core list: every core of every cable of one reading, then every harness wire (CO1-CO4, model-0214, R6553)."""

lazy from fransys_model.kernel import Id, Model
lazy from fransys_model.vocab.core import Item, Terminal, Unit

from .cable_cores import cable_print_context, cable_rows
from .cable_drawing import wire_harness_subjects
from .core_pairs import cable_form_words, cable_product, core_pair_word, drawn_pairs
from .designation import printed_designation
from .facts.cores import conductor_count, has_earth_core
from .facts.house_settings import word
from .facts.unit_index import item_unit
from .harness import cable_list_rows, cable_list_rows_of
from .harness_wires import harness_wire_ends
from .open_cores import open_core_rows
from .order import in_designation_order
from .rows_cores import CoreListRow
from .texts.core_text import join_words, quantity_text
from .texts.end_text import end_parts
lazy from .rows import CableRow
lazy from .rows_cores import OpenCoreRow
lazy from .texts.context import PrintContext


def cable_type_text(model: Model, cable: Id[Item]) -> str:
    """The core list's Type: the heading's form words, or `<cores>x<mm2>` unpaired, `G` with a GNYE core; "" for no product."""
    product = cable_product(model, cable)
    if product is None:
        return ""
    size = product.cross_section_mm2
    size_text = quantity_text(size, unknown=word(model, "unknown") if size is None else "")
    words = cable_form_words(product.pairs, size_text, screened=product.shielded)
    if not product.pairs:
        times = "G" if has_earth_core(product) else "x"
        words.insert(0, f"{conductor_count(product)}{times}{size_text}")
    return ", ".join(words)


def _end(model: Model, port: Id[Terminal] | None, ctx: PrintContext) -> tuple[str, str]:
    """The device and pin cells of the end at `port`; both "" for none."""
    if port is None:
        return "", ""
    device, pin = end_parts(model, port, ctx)
    return device, pin.removeprefix(":")


def _cable_core_rows(model: Model, cable: Id[Item], unit: Id[Unit] | None) -> list[CoreListRow]:
    """The rows of one cable by core number; a spare parked on a pin has it as `end_a`."""
    marks = drawn_pairs(model, cable)
    spare = word(model, "spare")
    type_text = cable_type_text(model, cable)
    ctx = cable_print_context(model, unit)

    cores: list[tuple[CableRow | OpenCoreRow, Id[Terminal] | None, Id[Terminal] | None, str]]
    cores = [(row, row.end_a, row.end_b, "") for row in cable_rows(model, cable, unit=unit)]
    cores += [(row, row.at, None, spare if row.spare else "") for row in open_core_rows(model, cable, unit=unit)]
    rows = []
    for row, a, b, note in cores:
        (end_a, pin_a), (end_b, pin_b) = _end(model, a, ctx), _end(model, b, ctx)
        rows.append(
            CoreListRow(
                item=cable,
                cable=row.cable_designation,
                type=type_text,
                core=row.index,
                colour=row.colour,
                pair=core_pair_word(marks, row.index),
                end_a=end_a,
                pin_a=pin_a,
                end_b=end_b,
                pin_b=pin_b,
                note=note,
            )
        )
    return sorted(rows, key=lambda row: row.core or 0)  # a cable's row always has a number


def _wire_core_rows(model: Model, harness: Id[Item], unit: Id[Unit] | None) -> list[CoreListRow]:
    """One row per single wire of `harness`: no core number, no pair; the size stands with the colour."""
    designation = printed_designation(model, harness, unit=unit)
    rows = []
    for row, (end_a, pin_a), (end_b, pin_b) in harness_wire_ends(model, harness, unit):
        size_text = join_words(row.colour, quantity_text(row.cross_section_mm2, "mm²"))
        rows.append(
            CoreListRow(
                item=harness,
                cable=designation,
                type=size_text,
                core=None,
                colour=size_text,
                pair="",
                end_a=end_a,
                pin_a=pin_a.removeprefix(":"),
                end_b=end_b,
                pin_b=pin_b.removeprefix(":"),
                note="",
            )
        )
    return rows


def core_list_rows_of(model: Model, cables: set[Id[Item]], harnesses: tuple[Id[Item], ...] = (), *, unit: Id[Unit] | None) -> tuple[CoreListRow, ...]:
    """The rows of exactly `cables`, read in `unit`'s reading in cable-list order, then of `harnesses`' wires."""
    listed = cable_list_rows_of(model, cables, unit=unit)
    of_cables = tuple(row for one in listed for row in _cable_core_rows(model, one.cable, unit))
    return of_cables + tuple(row for harness in in_designation_order(model, harnesses) for row in _wire_core_rows(model, harness, unit))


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
    return core_list_rows_of(model, {listed.cable for listed in cable_list_rows(model, unit=unit)}, harnesses, unit=unit)
