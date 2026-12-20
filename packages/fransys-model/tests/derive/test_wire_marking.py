"""`marking_text` and `wire_marking` (WM4): one spelling of a wire's colour and size, and which wire mode (b) leaves unmarked."""

from decimal import Decimal
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from plant import Plant
from query_builders import make_labelled
from test_wire_rows_pass import _TABLE, _facet, _hinted, _load

from fransys_model.derive import cell_text, resolve_wire_rows, wire_marking
from fransys_model.derive.texts.core_text import marking_text, quantity_text
from fransys_model.kernel import SchemaError, decimal_text, make_id
from fransys_model.vocab import RowSpec, WiringTable

if TYPE_CHECKING:
    from fransys_model.kernel import Id, Model
    from fransys_model.vocab.connectivity import Conductor


@pytest.mark.parametrize(
    ("colour", "size", "text"),
    [("BK", "1.0", "BK 1"), ("BU", "2.50", "BU 2.5"), ("RD", "10", "RD 10"), ("GNYE", "1.50E+1", "GNYE 15"), ("BK", None, "BK")],
)
def test_a_marking_is_the_colour_then_the_size_with_no_trailing_zero_or_exponent(colour: str, size: str | None, text: str) -> None:
    """Fails if the size is spelled `str(mm2)` ("1.0", "10" as "1E+1"), or an unknown size leaves a trailing space."""
    assert marking_text(colour, None if size is None else Decimal(size)) == text


def _wire(size: str | None, other: str = "WH", *, hinted: bool = True, table: bool = True) -> tuple[Model, Id[Conductor]]:
    """A wire on an unnamed signal: hinted: series OTHER row `other`; else a `d.wiring()` wire (black 0.75). The design OTHER row is its own."""
    plant = Plant()
    plant.net("sig", (a := _load(plant, "a"), b := _load(plant, "b")), name="SIG1")
    if hinted:
        _hinted(plant, a, b, "w", size, table={**_TABLE, "OTHER": RowSpec(colour=other, cross_section_mm2=None)})
    else:
        make_labelled(plant, "w", a, b, None)
    if table:
        row = RowSpec(colour="WH", cross_section_mm2=None) if hinted else RowSpec(colour="black", cross_section_mm2=Decimal("0.75"))
        plant.add(WiringTable(id=make_id(WiringTable, ("t",)), key=("t",), rows=frozendict({**_TABLE, "OTHER": row})))
    model, findings = resolve_wire_rows(plant.model())
    assert findings == ()
    return model, _facet(model).subject


@pytest.mark.parametrize(
    ("size", "other", "marks", "hinted"),
    [
        pytest.param(None, "WH", ("WH 0.5", None), True, id="the-default-wire"),
        pytest.param("0.75", "WH", ("WH 0.75", "WH 0.75"), True, id="another-size"),
        pytest.param(None, "BK", ("BK 0.5", "BK 0.5"), True, id="series-table-moves-other"),
        pytest.param(None, "WH", ("black 0.75", None), False, id="no-hint"),
    ],
)
def test_mode_differing_reads_the_design_table(size: str | None, other: str, marks: tuple[str, str | None], *, hinted: bool) -> None:
    """Fails if (b) marks the design's own OTHER wire (hinted or not), compares the colour alone, or reads the series OTHER row."""
    model, wire = _wire(size, other, hinted=hinted)
    assert (wire_marking(model, wire, "all"), wire_marking(model, wire, "differing")) == marks


def test_a_model_with_no_design_table_refuses_mode_differing() -> None:
    """Fails if mode (b) guesses a default when the model has no `WiringTable` (one not built through `fr.design`)."""
    model, wire = _wire(None, table=False)
    with pytest.raises(SchemaError, match="no wiring_table record"):
        wire_marking(model, wire, "differing")


def test_a_cable_core_has_no_wire_marking() -> None:
    """Fails if a core reaches the wire facets and raises KeyError: its marking is the WM-CORE-MARK row's (R5628 (3))."""
    plant = Plant()
    core = plant.core(_load(plant, "a"), _load(plant, "b"), key="c1", carrier=plant.item("W1"))
    assert wire_marking(plant.model(), core, "all") is None


@pytest.mark.rule("G10-TEXT")
@pytest.mark.parametrize("size", [pytest.param("12345678901234567890123456789.5", marks=pytest.mark.rule("SIZE-TEXT"), id="SIZE-TEXT")])
def test_a_size_is_spelled_by_decimal_text_in_the_drawing_and_the_list(size: str) -> None:
    """Fails if `normalize()` rounds a long size to 28 digits, or a list cell or `quantity_text` prints `str(mm2)` ("1.50")."""
    assert (quantity_text(Decimal("1.50"), "mm²"), quantity_text(Decimal(10))) == ("1.5 mm²", "10")
    assert quantity_text(Decimal(size)) == decimal_text(Decimal(size)) == size
    assert (cell_text(Decimal("1.50")), cell_text(Decimal("1E+1"))) == ("1.5", "10")


def test_every_marking_an_output_prints_comes_through_wire_marking() -> None:
    """Fails if any package source but `derive.wire_marking` calls `marking_text`: a marking skips mode (b) (R5676)."""
    packages = Path(__file__).resolve().parents[3]
    callers = {p.relative_to(packages).as_posix() for p in packages.glob("*/src/**/*.py") if "marking_text(" in p.read_text(encoding="utf-8")}
    assert callers == {"fransys-model/src/fransys_model/derive/wire_marking.py", "fransys-model/src/fransys_model/derive/texts/core_text.py"}
