"""`drawn_findings` refuses a count taken from a build that drew nothing or shows an undeclared ERROR (designer R5037)."""

from types import SimpleNamespace

import _field_designs
import fransys as fr
import pytest
from _expected_codes import DECLARED
from _field_designs import drawn_findings


def _error(code: str) -> SimpleNamespace:
    return SimpleNamespace(code=code, severity=fr.Severity.ERROR)


def test_a_build_with_no_page_is_refused() -> None:
    with pytest.raises(AssertionError, match="drew no page"):
        drawn_findings(SimpleNamespace(page_svgs={}))  # ty: ignore[invalid-argument-type] - the guard reads page_svgs first


def test_an_undeclared_error_is_refused_and_a_declared_one_passes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(_field_designs.fr, "check", lambda _result: (_error("UNIT_BOUNDARY_BYPASSED"),))
    built = SimpleNamespace(page_svgs={"p": "<svg/>"})
    with pytest.raises(AssertionError, match="UNIT_BOUNDARY_BYPASSED"):
        drawn_findings(built)  # ty: ignore[invalid-argument-type] - a stand-in build result
    DECLARED.add("UNIT_BOUNDARY_BYPASSED")
    assert [f.code for f in drawn_findings(built)] == ["UNIT_BOUNDARY_BYPASSED"]  # ty: ignore[invalid-argument-type]
