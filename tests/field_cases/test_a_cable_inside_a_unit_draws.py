"""Field case: a cable that belongs to a unit builds and its unit's pages render.
The bug: `fr.build` raised `SchemaError` in the reader of a cable's line ends, which read only cables outside any unit.
Fixed by the rule, no record named: a cable's line ends are one fact wherever it sits (`unit_cables`)."""

import tempfile
from pathlib import Path

import fransys as fr
from _factory import folded
from _field_designs import fc_design
from _field_shared import relay_cab
from _model_build_cover import SYSTEM_PAGES, cabinet_document


@folded
def _built() -> fr.BuildResult:
    """Built in the tests' bodies, so a build error is a test FAILURE, not a fixture error."""
    with tempfile.TemporaryDirectory() as tmp:
        looms_cover = Path(tmp) / "looms.md"
        looms_cover.write_text("# Looms\n", encoding="utf-8")
        d = fc_design("Demo plant", customer="Demo Co", author="d", date="2026-01-01", text="first", created="AB")
        cab = d.location("CAB", "Cabinet")
        d.add(relay_cab, "U1", location=cab)
        schematic = cabinet_document("demo-cab")
        looms = fr.document("system", None, pages=SYSTEM_PAGES, cover=looms_cover)
        return fr.build(d, schematic, looms)


def test_the_unit_with_a_cable_builds_and_has_no_error() -> None:
    """The build raises nothing and `check` finds no ERROR."""
    errors = [f.code for f in fr.check(_built()) if f.severity.name == "ERROR"]
    assert errors == []


def test_the_unit_pages_write(tmp_path: Path) -> None:
    """`write` renders the documents into PDF files."""
    assert any(p.suffix == ".pdf" for p in fr.write(_built(), tmp_path))
