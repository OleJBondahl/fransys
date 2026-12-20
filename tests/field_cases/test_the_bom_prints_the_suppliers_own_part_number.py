"""Field case: a purchaser orders from one supplier and wants that supplier's own part number beside the manufacturer's on the BOM.
The bug: none; the part file's `[[supply]]` table was read by nothing. A project sets `[lists.bom] supplier` and adds the column.
Fixed by PART-OWN-NUMBER (R5219, R5223): the line value `supplier_part_number`, "" for a part with no supply of that supplier."""

import csv
import io
from typing import Any
lazy from pathlib import Path

import fransys as fr
from _factory import built
from _model_build_cover import cabinet_document
from fransys_reports import bom_csv

_SIX = ("mpn", "revision", "manufacturer", "description", "count", "designations")
_COLUMN = '[[lists.bom.columns]]\nfield = "{0}"\npdf = "{1}"\ncsv = "{2}"\n'
_RELAY = "DEMO-RLY-2CO-24"
_PSU = "DEMO-PSU-24"  # a demo part with no `[[supply]]`


def _rows(tmp_path: Path, supplier: str | None) -> dict[str, dict[str, Any]]:
    """The BOM CSV rows by mpn of a relay and a power supply, the project listing the six default columns and the supplier's number."""
    words = {"description": ("description", "csv_description")}
    columns = "".join(_COLUMN.format(f, *words.get(f, (f"head_{f}", f"csv_{f}"))) for f in (*_SIX, "supplier_part_number"))
    chosen = "" if supplier is None else f'[lists.bom]\nsupplier = "{supplier}"\n'
    path = tmp_path / "fransys.toml"
    path.write_text(chosen + columns, encoding="utf-8")
    d = fr.design("demo_parts")
    cabinet = d.location("C1", "Cabinet")
    k1 = d.device("K1", _RELAY, location=cabinet)
    g1 = d.device("G1", _PSU, location=cabinet)
    d.ac_supply("MAINS", 230, g1.input["L"], n=g1.input["N"])
    dc = d.dc_supply("24VDC", g1)
    with d.group("FIELD", "Feed"):
        fr.series(dc.plus, k1.coil, dc.minus, wire=("BU", 0.75))
    result = built(d, cabinet_document(cabinet), settings=fr.settings(path))
    return {r["mpn"]: r for r in csv.DictReader(io.StringIO(bom_csv(result.model)))}


def test_the_chosen_suppliers_number_prints_beside_the_manufacturers(tmp_path: Path) -> None:
    rows = _rows(tmp_path, "Demo Supply")
    assert rows[_RELAY]["supplier_part_number"] == "DS-0001"
    assert rows[_PSU]["supplier_part_number"] == ""


def test_no_supplier_or_another_one_leaves_the_cell_empty(tmp_path: Path) -> None:
    for supplier in (None, "Nobody"):
        assert {r["supplier_part_number"] for r in _rows(tmp_path, supplier).values()} == {""}
