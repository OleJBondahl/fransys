"""`fr.layout.keep_together(*groups)`: authored groups the cut keeps in one row of one page (KEEP-TOGETHER-HINT)."""

from typing import Any

import fransys as fr
import pytest
from _dd_core import pages_with
from _expected_codes import expect_codes
from _factory import built
from _model_build_cover import cabinet_document
from fransys.colours import BU


def _circuit(d: Any, n: int) -> None:
    """A supply, a contact and a lamp, wired in the group open at the call."""
    k, h, g = d.device(f"K{n}", "DEMO-RLY-2CO-24"), d.device(f"H{n}", "DEMO-LAMP-24"), d.device(f"G{n}", "DEMO-PSU-24")
    fr.series(getattr(g.output, "+"), k.co_1[11], h.lamp[1], wire=(BU, 0.5))
    fr.series(h.lamp[2], getattr(g.output, "-"), wire=(BU, 0.5))


def _inputs(sizes: tuple[int, ...], keep: tuple[int, ...]) -> tuple[Any, Any]:
    """One group per size, in order, each of that many circuits; `keep` lists the indices handed to keep_together."""
    d = fr.design("demo_parts", location="CAB")
    d.project(title="Keep together", number="P-1", customer="Example Co", revision=1, author="OJB")
    d.revision(1, date="2026-12-18", text="First issue", created="XX")
    cab = d.location("CAB", "Cabinet")
    groups, n = [], 0
    for i, count in enumerate(sizes):
        with d.group(f"P{i + 1}", f"Pump {i + 1}") as group:
            for _ in range(count):
                n += 1
                _circuit(d, n)
        groups.append(group)
    fr.layout.order(*groups)
    if keep:
        fr.layout.keep_together(*(groups[i] for i in keep))
    return d, cabinet_document(cab)


def _pages_of(result: fr.BuildResult, first: int, last: int) -> set[Any]:
    return {page for n in range(first, last + 1) for page in pages_with(result.model, f"-K{n}")}


@pytest.fixture(scope="module")
def plain() -> fr.BuildResult:
    return built(*_inputs((10, 12, 10), ()))


@pytest.fixture(scope="module")
def kept() -> fr.BuildResult:
    return built(*_inputs((10, 12, 10), (1,)))


@pytest.mark.rule("G13-LISTS-AND-VIEWS")
@pytest.mark.parametrize("member", [pytest.param(1, marks=pytest.mark.rule("KEEP-TOGETHER-HINT"), id="KEEP-TOGETHER-HINT")])
def test_the_kept_group_stands_on_one_page(plain: fr.BuildResult, kept: fr.BuildResult, member: int) -> None:
    """The kept group's circuits are drawn on one page, and keeping it costs no page the plain build did not need."""
    assert len(_pages_of(kept, 10 + member, 22)) == 1
    assert [len(_pages_of(r, 23, 32)) for r in (plain, kept)] == [1, 1]
    assert _pages_of(kept, 23, 32) == _pages_of(plain, 23, 32)
    assert len(kept.drawings) == len(plain.drawings)
    assert [f.code for f in kept.findings if f.severity is fr.Severity.ERROR] == []


@pytest.fixture(scope="module")
def oversize() -> fr.BuildResult:
    return built(*_inputs((1, 24), (1,)))


@pytest.mark.rule("KEEP-TOGETHER-HINT")
def test_a_group_no_page_holds_is_one_warning_naming_the_fix(oversize: fr.BuildResult) -> None:
    """A group of twenty-four circuits does not fit a page: one KEEP_TOGETHER_SPLIT WARNING, with the registry's fix."""
    (found,) = [f for f in oversize.findings if f.code == "KEEP_TOGETHER_SPLIT"]
    assert found.severity is fr.Severity.WARNING
    assert "P2" in found.message
    assert "paper A2" in found.fix


@pytest.mark.rule("KEEP-TOGETHER-HINT")
def test_a_keep_together_group_that_draws_nothing_is_one_error() -> None:
    """The one group-naming check gives exactly one ERROR, naming the group and the fix."""
    d, document = _inputs((2, 2), ())
    with d.group("P9", "Empty") as empty:
        pass
    fr.layout.keep_together(empty)
    result = built(d, document)
    expect_codes(result, "KEEP_TOGETHER_GROUP_DRAWS_NOTHING")
    (found,) = [f for f in result.findings if f.code == "KEEP_TOGETHER_GROUP_DRAWS_NOTHING"]
    assert found.severity is fr.Severity.ERROR
    assert "=P9" in found.message
    assert "drop the hint" in found.message


@pytest.mark.rule("KEEP-TOGETHER-HINT")
def test_a_non_group_and_a_repeat_are_refused_at_the_call() -> None:
    """A device handle is not a group; a group named twice is an AuthorError naming the first call."""
    d = fr.design("demo_parts", location="CAB")
    k1 = d.device("K1", "DEMO-RLY-2CO-24")
    with pytest.raises(fr.AuthorError, match=r"e\.g\. fr\.layout\.keep_together\("):
        fr.layout.keep_together(k1)
    with d.group("P1", "Pump 1") as p1:
        _circuit(d, 1)
    fr.layout.keep_together(p1)
    with pytest.raises(fr.AuthorError, match=r"\(=P1\) is given twice, first at .*test_keep_together_hint\.py:\d+: drop one call"):
        fr.layout.keep_together(p1)
