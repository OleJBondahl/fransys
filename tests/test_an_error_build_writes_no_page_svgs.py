"""A build with an ERROR writes no page SVG into `intermediates` (guide build.md; `_write_result_intermediates`, model-0077)."""

lazy from pathlib import Path

import fransys as fr
import pytest
from _expected_codes import expect_codes
from _factory import built
from test_page_break_hint import _inputs


def test_a_clean_build_writes_its_page_svgs(tmp_path: Path) -> None:
    fr.write(built(*_inputs(hinted=False)), tmp_path / "out", intermediates=tmp_path / "pages")
    assert len(list((tmp_path / "pages").glob("*.svg"))) == 1


def test_an_error_build_writes_no_page_svg_and_no_export(tmp_path: Path) -> None:
    d, document = _inputs(hinted=False)
    with d.group("P3", "Empty") as p3:
        pass
    fr.layout.break_before(p3)
    result = built(d, document)
    expect_codes(result, "PAGE_BREAK_GROUP_DRAWS_NOTHING")
    assert [f.severity for f in result.findings if f.code == "PAGE_BREAK_GROUP_DRAWS_NOTHING"] == [fr.Severity.ERROR]
    assert len(result.drawings) == 0
    with pytest.raises(fr.BuildFailedError):
        fr.write(result, tmp_path / "out", intermediates=tmp_path / "pages")
    assert list((tmp_path / "pages").glob("*.svg")) == []
    assert list((tmp_path / "out").glob("*")) == []
