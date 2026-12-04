"""`BuildFailedError` prints each finding under one `CODE (severity):` head (BUILD-MESSAGES M6)."""

from typing import Any

import fransys as fr
import pytest
from _factory import built
from fransys._codes import BY_CODE
from fransys._finding_text import described, filled_fix
from fransys.pipeline import BuildFailedError

from fransys_model.kernel import SchemaError

SITE = "https://olejbondahl.github.io/fransys/"
_DESIGN = fr.design("demo_parts")
_DESIGN.device("X1", "DEMO-CONN-2P")
_DESIGN.device("X2", "DEMO-CONN-2P")


def _model() -> Any:
    return built(_DESIGN).model


def _row_url(info) -> str:
    """The independent spelling of the row URL: site, version, page, code anchor."""
    return f"{SITE}{fr.__version__}/guide/{info.page}/#{info.code.lower()}"


def _finding(message: str) -> fr.Finding:
    return fr.Finding(
        code="UNIT_REVISION_CLASH",
        severity=fr.Severity.ERROR,
        subjects=(),
        message=message,
        fix="Write: x",
    )


def test_a_raw_message_prints_one_head_and_its_subjects_once() -> None:
    subject = next(i for i in _model().origins if i.kind == "item")
    finding = fr.Finding(code="UNIT_REVISION_CLASH", severity=fr.Severity.ERROR, subjects=(subject,), message="two releases", fix="Write: x")
    text = str(BuildFailedError((finding,), model=_model()))
    assert text.startswith(described(finding, _model()))
    assert text.count("UNIT_REVISION_CLASH") == 1
    assert text.count("  subject: ") == 1


def test_a_message_quoting_the_head_still_gets_its_own_head() -> None:
    quoted = "UNIT_REVISION_CLASH (error): two releases"
    text = str(BuildFailedError((_finding(quoted),), model=_model()))
    assert text.startswith(f"UNIT_REVISION_CLASH (error): {quoted}")


def test_an_error_ends_with_its_fix_and_findings_row_url() -> None:
    info_fix = BY_CODE["EXPORT_NAME_CLASH"].fix
    finding = fr.Finding(
        code="EXPORT_NAME_CLASH",
        severity=fr.Severity.ERROR,
        subjects=tuple(i for i in _model().origins if i.kind == "item")[:2],
        message="two subjects",
        fix=info_fix,
    )
    info = BY_CODE["EXPORT_NAME_CLASH"]
    lines = str(BuildFailedError((finding,), model=_model())).splitlines()
    assert lines[-2:] == [f"  fix: {filled_fix(finding, _model())}", f"  see: {_row_url(info)}"]


def _templated(fix: str, subjects: tuple[Any, ...] = ()) -> fr.Finding:
    return fr.Finding(
        code="UNIT_REVISION_CLASH",
        severity=fr.Severity.ERROR,
        subjects=subjects,
        message="m",
        fix=fix,
    )


def test_a_subject_placeholder_prints_the_subjects_text_and_others_stay_literal() -> None:
    subject = next(i for i in _model().origins if i.kind == "item")
    finding = _templated("Move <subject> to <preset>", (subject,))
    text = str(BuildFailedError((finding,), model=_model()))
    assert "  fix: Move " in text
    assert "<subject>" not in text
    assert " to <preset>" in text
    assert finding.fix == "Move <subject> to <preset>"


def test_a_subject_placeholder_with_no_subject_raises() -> None:
    with pytest.raises(SchemaError, match=r"UNIT_REVISION_CLASH.*<subject>.*Move <subject>"):
        BuildFailedError((_templated("Move <subject>"),), model=_model())
