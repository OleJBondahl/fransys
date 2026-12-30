"""The seven list/BOM pages: tables over model-wide or per-subject derive rows.

The column lists, the column headings and the cell text are `fransys_model.derive`'s own, the
same ones `fransys_reports.csv` prints from.
"""

from itertools import groupby
from typing import TYPE_CHECKING

from fransys_model.derive import (
    cable_list_rows_of,
    column_rows,
    connector_item,
    connector_rows_of,
    continued_heading,
    core_list_rows_of,
    cores_text,
    document_bom_lines,
    document_designation_rows,
    document_plc_tables,
    document_scope,
    document_unit,
    document_wire_rows,
    is_own_unit_root,
    item_description,
    list_columns,
    list_context,
    list_pdf_columns,
    list_pdf_heading,
    plc_list_rows,
    printed_designation,
    strip_side_headings,
    terminal_rows,
)

from ._flow import flow_columns
from ._lists_cells import _cell_typst, _kept_columns, _widths
from ._lists_terminal import _terminal_table
from ._marks import LIST_HEADING
from ._sizes import rule_of, thick_of
from ._tables import WHOLE, Split, merged_rows, ruled_rows, table_source
from ._typst import description_par, literal

if TYPE_CHECKING:
    from fransys_model.derive import (
        AspectNodeId,
        CableListRow,
        ConnectorRow,
        CoreListRow,
        DocumentRow,
        ItemId,
        PlcChannelRow,
        TerminalRow,
        UnitId,
    )
    from fransys_model.kernel import Model

    from ._doc import BridgeInputs


def _carried(model: Model, title: str) -> str:
    """The heading a carried table repeats; none for a table with no title."""
    return continued_heading(model, title) if title else ""


_WIDE = {  # per list, the free-text columns (`1fr`, pdf-0008): `auto` ones would starve a `1fr`
    "plc": ("wired_to", "signal_name", "description"),
    "wires": ("from_", "to", "ends"),  # pdf-0027
    "designations": ("description",),
    "connectors": ("net", "ends"),
    "cables": ("description", "from_label", "to_label"),
    "cores": ("end_a", "end_b"),
    "bom": ("description", "designations"),
}


_MERGED = {  # per list with merged cells (`merged_rows`), a column's parent; a group's first member rules it off
    "cores": {"pin_a": "end_a", "pin_b": "end_b"},
}


def _table(
    model: Model,
    name: str,
    headers: tuple[str, ...],
    rows: list[tuple[object, ...]],
    split: Split = WHOLE,
) -> str:
    """The list table: `""` if no rows or all blank (pdf-0019, 0011); `_WIDE` columns: `1fr`.

    `name` is the list whose headings the columns take; `split` carries the heading a carried table
    repeats (pdf-0027) and the row groups that never split.
    """
    if not rows:
        return ""
    kept = _kept_columns(rows, len(headers))
    if not kept:
        return ""
    names = [f"strong(text({literal(list_pdf_heading(model, name, headers[i]))}))" for i in kept]
    body = [[_cell_typst(row[i]) for i in kept] for row in rows]
    widths = _widths([headers[i] in _WIDE[name] for i in kept])
    if name in _MERGED and split[2] is not None:
        keys = [group[0] for group in split[2]]
        body = ruled_rows(merged_rows(body, [headers[i] for i in kept], split[2], _MERGED[name]), keys, thick_of(model))
    return table_source(widths, names, body, rule=rule_of(model), split=split)


def plc_channel_rows_for(model: Model, record: DocumentRow) -> tuple[PlcChannelRow, ...]:
    """The PLC_LIST rows of `document_plc_tables`."""
    return tuple(row for table in document_plc_tables(model, record.id) for row in table.rows)


def plc_list_page(model: Model, record: DocumentRow, *, share_pct: float, gutter_pct: float) -> str:
    """The PLC_LIST: a headed table per `document_plc_tables` entry in two columns."""
    unit = document_unit(model, record.id)
    sections = []
    for number, table in enumerate(document_plc_tables(model, record.id)):
        title = _list_title(model, table.item, unit, table.designation)
        rows: list[tuple[object, ...]] = list(plc_list_rows(model, table.rows))
        sections.append(
            _list_heading(title)
            + _table(
                model,
                "plc",
                list_columns(model, "plc"),
                rows,
                (_carried(model, title), f"plc{number}", tuple(row.channel for row in table.rows)),
            )
        )
    return flow_columns(sections, share_pct=share_pct, gutter_pct=gutter_pct)


def _list_context(model: Model, record: DocumentRow, subject: ItemId) -> AspectNodeId | None:
    """The location a list's ends print short against (model-0054 s4, `derive.list_context`)."""
    return list_context(model, subject, location=record.location)


def terminal_rows_for(model: Model, record: DocumentRow, strip: ItemId) -> tuple[TerminalRow, ...]:
    """`strip`'s `terminal_rows`, printed in `record`'s context (`_list_context`)."""
    return terminal_rows(
        model,
        strip,
        unit=document_unit(model, record.id),
        context=_list_context(model, record, strip),
    )


def wire_label_list_page(model: Model, record: DocumentRow, *, share_pct: float, gutter_pct: float) -> str:
    """The WIRE_LABEL_LIST table: the document's `document_wire_rows`."""
    wires = list_columns(model, "wires")
    table = _table(
        model,
        "wires",
        wires,
        column_rows(document_wire_rows(model, record.id), wires),
    )
    return flow_columns([table], share_pct=share_pct, gutter_pct=gutter_pct)


def designation_list_page(model: Model, record: DocumentRow, *, share_pct: float, gutter_pct: float) -> str:
    """The DESIGNATION_LIST table: the document's `document_designation_rows`."""
    columns = list_columns(model, "designations")
    rows = column_rows(document_designation_rows(model, record.id), columns)
    return flow_columns([_table(model, "designations", columns, rows)], share_pct=share_pct, gutter_pct=gutter_pct)


def document_cable_rows(model: Model, record: DocumentRow) -> tuple[CableListRow, ...]:
    """The cable list's rows: the cables the document's drawings draw, `scope.cables` (pdf-0042)."""
    scope = document_scope(model, record.id)
    return cable_list_rows_of(model, set(scope.listed_cables), unit=document_unit(model, record.id))


def cable_list_page(model: Model, record: DocumentRow) -> str:
    """The CABLE_LIST table: one row per cable the document's drawings draw (pdf-0042)."""
    columns = list_pdf_columns(model, "cables")
    rows = [
        tuple(cores_text(row.core_count, row.pairs) if n == "core_count" else getattr(row, n) for n in columns)
        for row in document_cable_rows(model, record)
    ]
    return _table(model, "cables", columns, rows)


def document_core_rows(model: Model, record: DocumentRow) -> tuple[CoreListRow, ...]:
    scope = document_scope(model, record.id)
    return core_list_rows_of(model, set(scope.listed_cables), scope.harnesses, unit=document_unit(model, record.id))


def core_list_page(model: Model, record: DocumentRow, *, piece_rows: int) -> str:
    """The CORE_LIST: one table, equal cells merged and each cable ruled off; a cable longer than `piece_rows` rows is cut into pieces."""
    columns = list_pdf_columns(model, "cores")
    cores = document_core_rows(model, record)
    pieces = [(item, i // piece_rows) for item, group in groupby(cores, key=lambda row: row.item) for i, _ in enumerate(group)]
    return _table(model, "cores", columns, [tuple(getattr(c, n) for n in columns) for c in cores], ("", "", pieces))


def bom_page(model: Model, record: DocumentRow) -> str:
    """The BOM table, scoped by `DocumentScope.bom_scope`."""
    bom = list_columns(model, "bom")
    rows = column_rows(document_bom_lines(model, record.id), bom)
    return _table(model, "bom", bom, rows)


def _list_title(model: Model, item: ItemId, unit: UnitId | None, designation: str | None = None) -> str:
    """A section's heading text, unit-relative; `""` for a unit's own root (model-0061).

    `designation` is the printed one when the caller has it (`PlcTable.designation`).
    """
    if is_own_unit_root(model, item, unit):
        return ""
    return printed_designation(model, item, unit=unit) if designation is None else designation


def _list_heading(title: str) -> str:
    """The level-2 heading of `title`, `""` for none."""
    return f"{LIST_HEADING}text({literal(title)}))\n" if title else ""


def terminal_list_page(
    model: Model,
    record: DocumentRow,
    bridge_inputs: BridgeInputs,
    *,
    share_pct: float,
    gutter_pct: float,
) -> str:
    """The TERMINAL_LIST section: a headed table per strip; unit-relative (pdf-0012)."""
    unit = document_unit(model, record.id)
    sections = []
    for number, strip in enumerate(document_scope(model, record.id).strips):
        if not (rows := terminal_rows_for(model, record, strip)):  # no rows, no page
            continue
        title = _list_title(model, strip, unit)
        sections.append(
            _list_heading(title)
            + description_par(item_description(model, strip))  # author-0013
            + _terminal_table(
                model,
                rows,
                strip_side_headings(model, strip),
                (_carried(model, title), f"term{number}"),
                bridge_inputs,
            )
        )
    return flow_columns(sections, share_pct=share_pct, gutter_pct=gutter_pct)


def _connector_rows_for_page(model: Model, record: DocumentRow) -> tuple[ConnectorRow, ...]:
    """The CONNECTOR_LIST rows: a unit's own, else the location's."""
    scope = document_scope(model, record.id)
    return connector_rows_of(model, scope.connector_items, unit=scope.unit, context=record.location)


def _wired(row: ConnectorRow) -> bool:
    """A wire, a net or a mate on any pin (pdf-0039)."""
    return any(pin.ends or pin.net is not None or pin.mate for pin in row.pins)


def _connector_section(model: Model, row: ConnectorRow, description: str, number: int) -> str:
    """One connector: heading, `description` (`""` once its item printed it) and table; unwired, one line (pdf-0030)."""
    if not _wired(row):
        return f"#par(text({literal('. '.join(filter(None, (f'{row.designation}: no pin wired', description))))}))\n"
    pins = list_pdf_columns(model, "connectors")
    return (
        _list_heading(row.designation)
        + description_par(description)
        + _table(
            model,
            "connectors",
            pins,
            column_rows(row.pins, pins),
            (_carried(model, row.designation), f"conn{number}", None),
        )
    )


def connector_list_page(model: Model, record: DocumentRow, *, share_pct: float, gutter_pct: float) -> str:
    """The CONNECTOR_LIST section (pdf-0030): a table per wired connector, then a line per unwired one."""
    sections, lines, described = [], {}, set()
    for number, row in enumerate(_connector_rows_for_page(model, record)):
        item = connector_item(model, row.connector)
        description = item_description(model, item)
        if not _wired(row):  # a dict: equal lines print once
            lines[_connector_section(model, row, description, number)] = None
            continue
        sections.append(_connector_section(model, row, "" if item in described else description, number))
        described.add(item)
    return flow_columns([*sections, *lines], share_pct=share_pct, gutter_pct=gutter_pct)
