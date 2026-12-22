"""The WRITE stage contract (TIER T2, TSR-T2-WRITE): `fr.write` of a build that holds no document, so nothing lays out.

A written file is a pure function of the model, and an ERROR finding stops every write before a file lands.
"""

import fransys as fr
import fransys_pdf
import pytest
from _factory import built
from demo_designs import cabinet_design
from fransys import BuildFailedError, Severity, pipeline

from fransys_model.kernel import Finding

from ._spy import spy

TIER = "T2"
__all__ = ["TIER"]  # the tier plan reads TIER; `__all__` shows the dead-code check it is read


_PLANTED = "DIAGRAM_BOX_OVERLAP"


def test_an_error_finding_blocks_every_export_names_its_origin_and_removes_the_stale_exports(tmp_path, monkeypatch) -> None:
    parts = fr.parts("demo_parts")
    result = built(parts, cabinet_design(parts).draft())
    subject = next(iter(result.model.origins))
    error = Finding(code=_PLANTED, severity=Severity.ERROR, subjects=(subject,), message="planted", fix="Write: x")
    monkeypatch.setattr(pipeline, "_overview", lambda model: (model, (error,)))
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    (out_dir / "bom.csv").write_text("stale", encoding="utf-8")
    (out_dir / "notes.txt").write_text("keep me", encoding="utf-8")
    with pytest.raises(BuildFailedError) as excinfo:
        fr.write(result, out_dir)
    assert all(f.severity is Severity.ERROR for f in excinfo.value.findings)
    origin = result.model.origins[subject]
    assert f"{origin.file}:{origin.line}" in str(excinfo.value)
    assert sorted(p.name for p in out_dir.iterdir()) == ["notes.txt"]


def test_a_build_with_no_document_checks_and_writes_with_no_layout_or_render_call(tmp_path, monkeypatch) -> None:
    parts = fr.parts("demo_parts")
    result = built(parts, cabinet_design(parts).draft(), fresh=True)
    calls = {name: spy(monkeypatch, pipeline, name) for name in ("lay_out_if_needed", "check_references_off_document")}
    calls["fransys_pdf.check"] = spy(monkeypatch, fransys_pdf, "check")
    fr.check(result)
    fr.write(result, tmp_path / "out", intermediates=tmp_path / "inter")
    assert {name: len(hits) for name, hits in calls.items()} == dict.fromkeys(calls, 0)
