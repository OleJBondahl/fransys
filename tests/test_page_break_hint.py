"""`fr.layout.break_before(group)`: an authored page break the cut honours, every check still run (PAGE-BREAK-HINT)."""

from collections import Counter
from typing import Any
lazy from pathlib import Path

import fransys as fr
import pytest
from _dd_core import pages_with
from _expected_codes import expect_codes
from _factory import built
from _model_build_cover import cabinet_document
from fransys.colours import BU

# The finished-drawing sweep codes that judge a page: none may rise with the hint.
JUDGES = ("CONNECTION_NOT_DRAWN", "DRAWING_SHORTS_NODES", "CONNECTION_DRAWN_TWICE", "OVERLAP", "TEXT_HIDES_TEXT", "OUT_OF_PAGE")


def _lamp_circuit(d: Any, n: str) -> Any:
    """A supply, a contact and a lamp, wired in the group open at the call; returns the supply."""
    k, h, g = d.device(f"K{n}", "DEMO-RLY-2CO-24"), d.device(f"H{n}", "DEMO-LAMP-24"), d.device(f"G{n}", "DEMO-PSU-24")
    fr.series(getattr(g.output, "+"), k.co_1[11], h.lamp[1], wire=(BU, 0.5))
    fr.series(h.lamp[2], getattr(g.output, "-"), wire=(BU, 0.5))
    return g


def _inputs(*, hinted: bool, common: bool = False) -> tuple[Any, Any]:
    """Two wired groups that share one schematic page; `hinted` breaks before the second, `common` joins their 0 V."""
    d = fr.design("demo_parts", location="CAB")
    d.project(title="Page break", number="P-1", customer="Example Co", revision=1, author="OJB")
    d.revision(1, date="2026-12-18", text="First issue", created="XX")
    cab = d.location("CAB", "Cabinet")
    with d.group("P1", "Pump 1") as p1:
        g1 = _lamp_circuit(d, "1")
    with d.group("P2", "Pump 2") as p2:
        g2 = _lamp_circuit(d, "2")
    if common:
        fr.series(getattr(g1.output, "-"), getattr(g2.output, "-"), wire=(BU, 0.5))  # one 0 V net: it crosses the break
    fr.layout.order(p1, p2)
    if hinted:
        fr.layout.break_before(p2)
    return d, cabinet_document(cab)


@pytest.fixture(scope="module")
def plain() -> fr.BuildResult:
    return built(*_inputs(hinted=False))


@pytest.fixture(scope="module")
def hinted() -> fr.BuildResult:
    return built(*_inputs(hinted=True))


def _judged(result: fr.BuildResult) -> Counter[str]:
    return Counter(f.code for f in result.findings if f.code in JUDGES)


@pytest.mark.rule("G13-LISTS-AND-VIEWS")
@pytest.mark.parametrize("tags", [pytest.param(("-K2", "-H2", "-G2"), marks=pytest.mark.rule("PAGE-BREAK-HINT"), id="PAGE-BREAK-HINT")])
def test_the_hinted_group_starts_its_own_page(plain: fr.BuildResult, hinted: fr.BuildResult, tags: tuple[str, ...]) -> None:
    """Proof 1: the hinted group is on pages of its own. UNDO: drop the `forced_break_before=True` line of `apply_hints`."""
    assert set(pages_with(plain.model, tags[0])) == set(pages_with(plain.model, "-K1"))
    one = set(pages_with(hinted.model, "-K1"))
    two = {page for tag in tags for page in pages_with(hinted.model, tag)}
    assert one
    assert two
    assert not one & two
    assert len(hinted.drawings) == len(plain.drawings) + 1


@pytest.mark.rule("PAGE-BREAK-HINT")
def test_every_check_runs_on_the_hinted_layout_and_none_rises(plain: fr.BuildResult, hinted: fr.BuildResult) -> None:
    """Proofs 2 and 3: the sweep judges the hinted pages; no judged count rises and nothing leaves the page."""
    assert _judged(hinted) <= _judged(plain)
    assert _judged(hinted)["OUT_OF_PAGE"] == 0
    overlaps = [sum(row.text_overlaps for row in fr.readability(r).pages) for r in (plain, hinted)]
    assert overlaps[1] <= overlaps[0]
    assert [f.code for f in hinted.findings if f.severity is fr.Severity.ERROR] == []


@pytest.mark.rule("PAGE-BREAK-HINT")
def test_the_compiled_page_svgs_hold_each_group_apart(hinted: fr.BuildResult, tmp_path: Path) -> None:
    """Proof 2, on the compiled output: K2's page SVG does not print K1, and the other way round."""
    fr.write(hinted, tmp_path / "out", intermediates=tmp_path / "pages")
    texts = [p.read_text(encoding="utf-8") for p in sorted((tmp_path / "pages").glob("*.svg"))]
    with_k1 = [t for t in texts if ">-K1<" in t]
    with_k2 = [t for t in texts if ">-K2<" in t]
    assert with_k1
    assert with_k2
    assert not [t for t in with_k2 if t in with_k1]


@pytest.mark.rule("PAGE-BREAK-HINT")
def test_a_non_group_is_refused_at_the_call_naming_the_fix() -> None:
    """Proof 4: a device handle is not a group."""
    d = fr.design("demo_parts", location="CAB")
    k1 = d.device("K1", "DEMO-RLY-2CO-24")
    with pytest.raises(fr.AuthorError, match=r"e\.g\. fr\.layout\.break_before\("):
        fr.layout.break_before(k1)


@pytest.mark.rule("PAGE-BREAK-HINT")
def test_a_break_before_a_group_that_draws_nothing_is_one_error() -> None:
    """Proof 4: the one group-naming check gives exactly one ERROR, naming the group and the fix."""
    d, document = _inputs(hinted=False)
    with d.group("P3", "Empty") as p3:
        pass
    fr.layout.break_before(p3)
    result = built(d, document)
    expect_codes(result, "PAGE_BREAK_GROUP_DRAWS_NOTHING")
    (found,) = [f for f in result.findings if f.code == "PAGE_BREAK_GROUP_DRAWS_NOTHING"]
    assert found.severity is fr.Severity.ERROR
    assert "=P3" in found.message
    assert "drop the hint" in found.message


@pytest.mark.rule("PAGE-BREAK-HINT")
def test_a_second_break_before_the_same_group_is_refused_naming_the_first() -> None:
    """Proof 4: a repeat call is an AuthorError at the call, not a silent merge of one identical record."""
    d = fr.design("demo_parts", location="CAB")
    with d.group("P1", "Pump 1") as p1:
        _lamp_circuit(d, "1")
    fr.layout.break_before(p1)
    with pytest.raises(fr.AuthorError, match=r"\(=P1\) is given twice, first at .*test_page_break_hint\.py:\d+: drop one call"):
        fr.layout.break_before(p1)


@pytest.mark.rule("PAGE-BREAK-HINT")
def test_a_net_that_crosses_the_break_is_still_drawn_as_a_link() -> None:
    """Proof 3: G1 and G2 share 0 V, the break puts them on two pages, and the cut's page-cut reference draws it."""
    plain, hinted = (built(*_inputs(hinted=h, common=True)) for h in (False, True))
    assert not set(pages_with(hinted.model, "-G1")) & set(pages_with(hinted.model, "-G2"))
    assert _judged(hinted)["CONNECTION_NOT_DRAWN"] == 0
    assert _judged(hinted) <= _judged(plain)
