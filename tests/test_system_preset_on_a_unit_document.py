"""A unit document may take the SYSTEM preset: its block diagram and cable list show that unit's own cables (UNIT-BLOCK-CABLE, R5887)."""

import fransys as fr
import fransys_parts
import pytest
from test_unit_name_worked_example import _single_cabinet_design, _the_cabinet_unit_id
from test_write_unit_worked_example import _cover

from fransys_model.derive import document_page_kinds, document_scope, harness_runs
from fransys_model.kernel import Severity
from fransys_model.vocab import PageKind
from fransys_model.vocab.tables import documents


def _built(tmp_path, preset):
    parts = fransys_parts.load("demo_parts")
    cover = _cover(tmp_path, "cabinet.md", "# Cabinet\n")
    unit = _the_cabinet_unit_id(fr.build(parts, _single_cabinet_design(parts).draft()).model)
    result = fr.build(parts, _single_cabinet_design(parts).draft(), fr.document(preset, unit, cover=cover))
    (document,) = documents(result.model)
    return result, document, unit


def test_the_system_preset_on_a_unit_keeps_the_block_diagram_and_the_cable_list(tmp_path):
    result, document, unit = _built(tmp_path, fr.DocumentPreset.SYSTEM)
    kinds = document_page_kinds(result.model, document)
    assert PageKind.BLOCK_DIAGRAM in kinds
    assert PageKind.CABLE_LIST in kinds
    scope = document_scope(result.model, document)
    assert scope.unit == unit
    assert not scope.top_level
    assert [c.cable for c in scope.cables]  # the unit's own cable, not the top level's
    assert harness_runs(result.model, document, kinds)
    assert not [f for f in result.findings if f.severity is Severity.ERROR]


def test_the_cabinet_preset_on_a_unit_is_unchanged(tmp_path):
    result, document, _ = _built(tmp_path, fr.DocumentPreset.CABINET_SCHEMATIC)
    assert PageKind.BLOCK_DIAGRAM not in document_page_kinds(result.model, document)


def test_the_system_preset_with_a_location_subject_is_still_refused(tmp_path):
    parts = fransys_parts.load("demo_parts")
    d = _single_cabinet_design(parts)
    location = d.location("PLACE", "A place")
    with pytest.raises(Exception, match="system document"):
        fr.build(parts, d.draft(), fr.document(fr.DocumentPreset.SYSTEM, location, cover=_cover(tmp_path, "c.md", "# C\n")))


def test_the_system_preset_on_a_unit_writes_its_pdf(tmp_path):
    result, _, unit = _built(tmp_path, fr.DocumentPreset.SYSTEM)
    written = fr.write(result, tmp_path / "out", unit=unit)
    (pdf,) = (p for p in written if p.name.endswith(".pdf"))
    assert pdf.stat().st_size > 0
