"""Field case: a unit holds two relays and a cable between their coils, with a CABLE_LIST page of its own.
The bug: cable_list_rows listed only top-level cables, so the unit's CABLE_LIST page and cables.csv lacked the cable.
Fixed by model-0191, a unit's documents list the unit's own cables; the system list keeps the top-level cables only."""

from typing import TYPE_CHECKING

import fransys as fr
import pytest
from _field_shared import relay_cab, relay_cab_with_cable_list
from fransys_pdf._lists import document_cable_rows, document_core_rows

from fransys_model import derive as model_derive
from fransys_model.derive import cable_list_rows_of
from fransys_model.vocab.tables import units as units_table

if TYPE_CHECKING:
    from pathlib import Path


def test_the_unit_cable_list_has_the_units_cable() -> None:
    """`cable_list_rows(model, unit=U1)` lists W1."""
    model = relay_cab_with_cable_list().model
    (unit,) = units_table(model)
    assert [row.designation for row in model_derive.cable_list_rows(model, unit=unit)] == ["-W1"]


def test_the_system_cable_list_has_no_unit_cable() -> None:
    """The unit=None list is the top-level cables: W1 is not one of them."""
    assert model_derive.cable_list_rows(relay_cab_with_cable_list().model) == ()


def test_the_units_cables_csv_has_the_units_cable(tmp_path: Path) -> None:
    """The write scoped to the unit puts W1 in its `cables.csv`."""
    written = fr.write(relay_cab_with_cable_list(), tmp_path, unit="demo-cab")
    (csv,) = [p for p in written if p.name.endswith("cables.csv")]
    assert "W1" in csv.read_text(encoding="utf-8")


def test_cable_list_rows_of_gives_the_listed_row_in_its_own_unit() -> None:
    """`cable_list_rows_of(model, {W1})` equals the unit list's row for W1."""
    model = relay_cab_with_cable_list().model
    (unit,) = units_table(model)
    listed = model_derive.cable_list_rows(model, unit=unit)
    assert cable_list_rows_of(model, {row.cable for row in listed}, unit=unit) == listed
    assert cable_list_rows_of(model, set(), unit=unit) == ()


def test_core_list_rows_of_reads_a_unit_cable_in_its_unit() -> None:
    """`core_list_rows_of(model, {W1})` equals the unit's core list, which has W1's cores."""
    model = relay_cab_with_cable_list().model
    (unit,) = units_table(model)
    listed = model_derive.core_list_rows(model, unit=unit)
    assert listed
    assert model_derive.core_list_rows_of(model, {row.cable for row in model_derive.cable_list_rows(model, unit=unit)}, unit=unit) == listed


@pytest.mark.rule("LIST")
@pytest.mark.parametrize("names", [pytest.param(["-U1-W1", "-U2-W1"], marks=pytest.mark.rule("LIST-CABLE-NAMES"), id="LIST-CABLE-NAMES")])
def test_a_location_holding_two_instances_names_each_cable_apart(names: list[str]) -> None:
    """A +CAB document reads each cable as its own reading does: -U1-W1, -U2-W1, never -W1 twice."""
    d = fr.design("demo_parts")
    cab = d.location("CAB", "Cabinet")
    d.add(relay_cab, "U1", location=cab)
    d.add(relay_cab, "U2", location=cab)
    model = fr.build(d, fr.document("cab", cab, pages=(fr.PageKind.CABLE_LIST,))).model
    (record,) = model_derive.document_rows(model)
    assert [row.designation for row in document_cable_rows(model, record)] == names
    assert {row.cable for row in document_core_rows(model, record)} == set(names)
