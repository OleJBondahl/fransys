"""The list columns and their headings are the settings tables: today's literals, one home."""

from dataclasses import replace
lazy from pathlib import Path

import fransys as fr
import pytest
from _factory import built
from derive_helpers import house_record, with_house
from plant import Plant

from fransys_model import derive
from fransys_model.kernel import Origin, SchemaError, evolve, make_id
from fransys_model.layout import Lists
from fransys_model.vocab.facets import SupplyFacet

# Per list, each column in order: (field, today's PDF heading, today's CSV header). The PDF
# connector table prints the pin fields only; the contents table has no CSV.
COLUMNS = {
    "terminal": (
        ("designation", "Designation", "designation"),
        ("group", "Group", "group"),
        ("index", "Index", "index"),
        ("internal_ends", "Side A", "side_a"),
        ("external_ends", "Side B", "side_b"),
        ("bridged_run", "Bridged run", "bridged_run"),
        ("feed_through", "feed_through", "feed_through"),  # not in the PDF: no heading word of its own (R5188)
    ),
    "plc": (
        ("pin", "Pin", "pin"),
        ("channel_name", "Channel name", "channel_name"),
        ("signal", "Signal", "signal"),
        ("signal_name", "Signal name", "signal_name"),
        ("description", "Description", "description"),
        ("wired_to", "Wired to", "wired_to"),
    ),
    "bom": (
        ("mpn", "Mpn", "mpn"),
        ("revision", "Revision", "revision"),
        ("manufacturer", "Manufacturer", "manufacturer"),
        ("description", "Description", "description"),
        ("count", "Count", "count"),
        ("designations", "Designations", "designations"),
    ),
    "wires": (
        ("from_", "From", "from"),
        ("to", "To", "to"),
        ("colour", "Colour", "colour"),
        ("cross_section_mm2", "Cross-section mm2", "cross_section_mm2"),
        ("ends", "Label", "label"),
    ),
    "designations": (
        ("designation", "Designation", "designation"),
        ("reference", "Reference", "reference"),
        ("description", "Description", "description"),
    ),
    "connectors": (
        ("designation", "Designation", "designation"),
        ("style", "Style", "style"),
        ("pincount", "Pincount", "pincount"),
        ("gender", "Gender", "gender"),
        ("marking", "Pin", "marking"),
        ("net", "Net", "net"),
        ("mate", "Mate", "mate"),
        ("ends", "Ends", "ends"),
    ),
    "cables": (
        ("designation", "Designation", "designation"),
        ("mpn", "Mpn", "mpn"),
        ("description", "Description", "description"),
        ("core_count", "Core count", "core_count"),
        ("cross_section", "Cross-section mm2", "cross_section_mm2"),
        ("length_mm", "Length mm", "length_mm"),
        ("from_label", "From label", "from_label"),
        ("to_label", "To label", "to_label"),
        ("pairs", "Pairs", "pairs"),
    ),
    "contents": (
        ("designation", "Designation", "Designation"),
        ("mpn", "MPN", "MPN"),
        ("description", "Description", "Description"),
        ("core_count", "Cores", "Cores"),
        ("cross_section", "Cross-section", "Cross-section"),
        ("length_mm", "Length mm", "Length mm"),
        ("ends", "Ends", "Ends"),
    ),
    "cores": (
        ("cable", "Designation", "cable"),
        ("type", "Type", "type"),
        ("core", "Core", "core"),
        ("colour", "Colour", "colour"),
        ("pair", "Pair", "pair"),
        ("end_a", "From", "end_a"),
        ("pin_a", "Pin", "pin_a"),
        ("end_b", "To", "end_b"),
        ("pin_b", "Pin", "pin_b"),
        ("note", "Note", "note"),
    ),
}
PDF_COLUMNS = {
    "terminal": ("designation", "group", "index", "internal_ends", "external_ends"),
    "cables": (
        "designation",
        "mpn",
        "description",
        "core_count",
        "cross_section",
        "length_mm",
        "from_label",
        "to_label",
    ),
    "connectors": ("marking", "net", "mate", "ends"),
}
CASES = [(name, *column) for name, columns in COLUMNS.items() for column in columns]


def _model(path: Path | None = None):
    return built(fr.design("demo_parts"), settings=fr.settings(path)).model


def test_the_lists_are_the_ruled_ones() -> None:
    assert tuple(COLUMNS) == (
        "terminal",
        "plc",
        "bom",
        "wires",
        "designations",
        "connectors",
        "cables",
        "contents",
        "cores",
    )


@pytest.mark.parametrize("name", COLUMNS)
def test_each_list_has_todays_columns(name: str) -> None:
    assert derive.list_columns(_model(), name) == tuple(c[0] for c in COLUMNS[name])


@pytest.mark.parametrize(("name", "columns"), PDF_COLUMNS.items())
def test_the_pdf_columns_are_the_ones_the_pdf_prints(name: str, columns: tuple[str, ...]) -> None:
    assert derive.list_pdf_columns(_model(), name) == columns


def test_a_list_with_no_pdf_columns_raises() -> None:
    with pytest.raises(SchemaError, match="no pdf_columns"):
        derive.list_pdf_columns(_model(), "bom")


@pytest.mark.parametrize(("name", "field", "heading", "header"), CASES)
def test_each_column_has_todays_pdf_heading_and_csv_header(name: str, field: str, heading: str, header: str) -> None:
    model = _model()
    assert derive.list_pdf_heading(model, name, field) == heading
    assert derive.list_csv_header(model, name, field) == header


def test_an_unknown_list_or_column_raises() -> None:
    model = _model()
    with pytest.raises(SchemaError, match='no list "nope"'):
        derive.list_columns(model, "nope")
    with pytest.raises(SchemaError, match='no column "nope"'):
        derive.list_pdf_heading(model, "bom", "nope")


def test_a_consumer_settings_file_reorders_a_list(tmp_path: Path) -> None:
    path = tmp_path / "fransys.toml"
    path.write_text(
        '[[lists.bom.columns]]\nfield = "description"\npdf = "description"\n'
        'csv = "csv_description"\n'
        '[[lists.bom.columns]]\nfield = "mpn"\npdf = "mpn"\ncsv = "csv_mpn"\n',
        encoding="utf-8",
    )
    model = _model(path)
    assert derive.list_columns(model, "bom") == ("description", "mpn")
    assert derive.list_pdf_heading(model, "bom", "mpn") == "MPN"
    assert derive.list_columns(model, "plc") == tuple(c[0] for c in COLUMNS["plc"])


def _supplier_numbers(supplier: str | None) -> dict[str, str]:
    """The `supplier_part_number` per mpn of two parts, one supplied by two suppliers, with the BOM supplier set to `supplier`."""
    plant = Plant()
    has, bare = plant.part("S"), plant.part("B")
    for key, subject, name, number in (("a", has, "Demo Supply", "DS-1"), ("b", has, "Other", "OT-9")):
        plant.add(SupplyFacet(id=make_id(SupplyFacet, (key,)), key=(key,), subject=subject, supplier=name, supplier_part_number=number, note=""))
    plant.item("s1", part=has, designation="K1")
    plant.item("b1", part=bare, designation="K2")
    lists = house_record(Lists)
    chosen = lists if supplier is None else replace(lists, suppliers=frozendict({"bom": supplier}))
    model = evolve(with_house(plant.model()), put=(chosen,), remove=(lists.id,), origin=Origin(file="t", line=0, note="t"))
    return {line.mpn: line.supplier_part_number for line in derive.bom_lines(model)}


def test_a_bom_line_carries_the_chosen_suppliers_own_part_number() -> None:
    assert _supplier_numbers("Demo Supply") == {"EXAMPLE-S": "DS-1", "EXAMPLE-B": ""}
    assert _supplier_numbers("Other") == {"EXAMPLE-S": "OT-9", "EXAMPLE-B": ""}
    assert _supplier_numbers("Nobody") == {"EXAMPLE-S": "", "EXAMPLE-B": ""}
    assert _supplier_numbers(None) == {"EXAMPLE-S": "", "EXAMPLE-B": ""}


def test_a_project_prints_the_supplier_part_number_column_with_the_default_heading_words(tmp_path: Path) -> None:
    path = tmp_path / "fransys.toml"
    path.write_text(
        '[[lists.bom.columns]]\nfield = "supplier_part_number"\npdf = "head_supplier_part_number"\ncsv = "csv_supplier_part_number"\n',
        encoding="utf-8",
    )
    model = _model(path)
    assert derive.list_pdf_heading(model, "bom", "supplier_part_number") == "Supplier part number"
    assert derive.list_csv_header(model, "bom", "supplier_part_number") == "supplier_part_number"
