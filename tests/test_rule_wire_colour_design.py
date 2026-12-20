"""WIRE-COLOUR and DESIGN-DECIDES: whole-class tests over every wiring row, every hinted wire and every hint record."""

import ast
from pathlib import Path

import fransys as fr
import pytest
from _expected_codes import expect_codes
from _factory import built
from fransys_author.surface._rows import DEFAULT_ROWS
from fransys_parts import lint
from gate_scan import src_modules
from test_a_motor_feeder_written_as_a_second_series_needs_its_size import _feeder

from fransys_model.derive.passes.wire_rows import _row
from fransys_model.vocab import WiringRow
from fransys_model.vocab.facets.wire import WireFacet
from fransys_model.vocab.facets.wire_row_hint import WireRowHint
from fransys_model.vocab.tables import conductors, facets_of

ROOT = Path(__file__).resolve().parent.parent
HOUSE = {
    WiringRow.DC_SUPPLY: "RD",
    WiringRow.DC_GROUND: "BK",
    WiringRow.PE: "GNYE",
    WiringRow.AC_L1: "BN",
    WiringRow.AC_L2: "BK",
    WiringRow.AC_L3: "GY",
    WiringRow.AC_N: "BU",
    WiringRow.DC_CONTROL: "WH",
    WiringRow.AC_CONTROL: "WH",
    WiringRow.DC_SIGNAL: "WH",
    WiringRow.OTHER: "WH",
}


def _control_design() -> fr.BuildResult:
    d = fr.design("demo_parts")
    dc = d.dc_supply("24VDC", d.device("G1", "DEMO-PSU-24"))
    run = d.terminal_strip("X1", "DEMO-TB-2.5").run("24V", 2, bridged=True, rail=fr.L_PLUS)
    x2 = d.terminal_strip("X2", "DEMO-TB-2.5")
    s1, k1 = d.device("S1", "DEMO-CTR-BLOCK-1NO1NC"), d.device("K1", "DEMO-RLY-2CO-24")
    fr.series(dc.plus, run, s1.make, k1.coil, x2, dc.minus, wire=0.75)
    return built(d)


@pytest.mark.rule("WIRE-COLOUR")
@pytest.mark.parametrize("row", list(WiringRow))
def test_the_default_table_holds_the_colour_of_every_row_and_no_size(row: WiringRow) -> None:
    assert DEFAULT_ROWS[row] == (HOUSE[row], None)


@pytest.mark.rule("WIRE-COLOUR")
def test_every_wire_of_a_row_takes_its_rows_colour_from_the_table() -> None:
    model = _control_design().model
    facets = {f.subject: f for f in facets_of(model, WireFacet).values()}
    hints = facets_of(model, WireRowHint).values()
    assert len(hints) >= 5
    for hint in hints:
        row, why = _row(model, hint, conductors(model)[hint.subject])
        assert row is not None, why
        assert facets[hint.subject].colour == hint.rows[row.value].colour == HOUSE[row]


@pytest.mark.rule("DESIGN-DECIDES")
def test_the_demo_parts_library_has_no_lint_finding() -> None:
    assert lint(ROOT / "examples/demo-parts/demo_parts") == ()


def _constructors(name: str) -> list[str]:
    """The modules of `packages/*/src` that call the record class `name`."""
    return [
        module
        for module, path in src_modules()
        if any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == name for n in ast.walk(ast.parse(path.read_text())))
    ]


@pytest.mark.rule("DESIGN-DECIDES")
@pytest.mark.parametrize(
    ("record", "writer"),
    [
        ("OrderHint", "fransys_author.design"),
        ("PageBreak", "fransys_author.design"),
        ("KeepTogether", "fransys_author.design"),
        ("WireRowHint", "fransys_author.wiring"),
    ],
)
def test_each_hint_record_has_one_writer(record: str, writer: str) -> None:
    assert _constructors(record) == [writer]


@pytest.mark.rule("DESIGN-DECIDES")
def test_a_finding_of_a_hinted_wire_names_the_hint() -> None:
    result = _feeder(None)
    expect_codes(result, "WIRE_ROW_UNRESOLVED")
    hints = set(facets_of(result.model, WireRowHint))
    refused = [f for f in result.findings if f.code == "WIRE_ROW_UNRESOLVED"]
    assert refused
    assert all(set(f.subjects) & hints for f in refused)
