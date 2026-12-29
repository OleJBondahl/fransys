"""`fr.layout.sheet(*groups)`: the named groups stand on a run of pages of their own (SHEET-HINT)."""

from collections import Counter
from types import SimpleNamespace
from typing import Any
lazy from collections.abc import Callable
lazy from pathlib import Path

import fransys as fr
import pytest
from _expected_codes import expect_codes
from _factory import built
from _model_build_cover import cabinet_document
from fransys.colours import BU

from fransys_model.derive import page_title
from fransys_model.layout import Page, layout_of

W = (BU, 0.5)
# The finished-drawing codes that judge a page: none may rise with the sheets.
JUDGES = ("CONNECTION_NOT_DRAWN", "DRAWING_SHORTS_NODES", "CONNECTION_DRAWN_TWICE", "OVERLAP", "TEXT_HIDES_TEXT", "OUT_OF_PAGE")


def _design() -> tuple[Any, Any]:
    d = fr.design("demo_parts", location="CAB")
    d.project(title="Sheets", number="P-1", customer="Example Co", revision=1, author="XX")
    d.revision(1, date="2026-12-22", text="First issue", created="XX")
    return d, cabinet_document(d.location("CAB", "Cabinet"))


def _strings(sizes: tuple[int, ...]) -> tuple[Any, Any, list[Any]]:
    """One group `P<n>` per size, in order, of that many supply-contact-lamp circuits."""
    d, document = _design()
    groups, n = [], 0
    for i, count in enumerate(sizes):
        with d.group(f"P{i + 1}", f"Pump {i + 1}") as group:
            for _ in range(count):
                n += 1
                k, h, g = d.device(f"K{n}", "DEMO-RLY-2CO-24"), d.device(f"H{n}", "DEMO-LAMP-24"), d.device(f"G{n}", "DEMO-PSU-24")
                fr.series(getattr(g.output, "+"), k.co_1[11], h.lamp[1], wire=W)
                fr.series(h.lamp[2], getattr(g.output, "-"), wire=W)
        groups.append(group)
    if len(groups) > 1:
        fr.layout.order(*groups)
    return d, document, groups


def _supply_case() -> tuple[Any, Any, list[Any]]:
    """A supply-only group, an emergency-stop group and four alike strings fed from the supply's rails."""
    d, document = _design()
    with d.group("G1", "Supply") as supply:
        g = d.device("G1", "DEMO-PSU-24")
        live = d.terminal_strip("X1", "DEMO-TB-2.5", 6).run("P", 6, bridged=True, rail=fr.L_PLUS)
        rail = d.terminal_strip("X2", "DEMO-TB-2.5", 6).run("M", 6, bridged=True, rail=fr.M)
        fr.series(getattr(g.output, "+"), live, wire=W)
        fr.series(getattr(g.output, "-"), rail, wire=W)
    with d.group("G2", "Emergency stop") as stop:
        k = d.device("K1", "DEMO-RLY-2CO-24")
        fr.series(live, d.device("S1", "DEMO-PB-NC").sw, k.coil, rail, wire=W)
    groups = [supply, stop]
    for n in range(1, 5):
        with d.group(f"G{n + 2}", f"String {n}") as group:
            q = d.device(f"Q{n}", "DEMO-CTR-3P-24")
            fr.series(live, d.device(f"F{n}", "DEMO-MCB-C6").element, q.aux, d.device(f"H{n}", "DEMO-LAMP-24").lamp, rail, wire=W)
            fr.series(live, d.device(f"S{n + 1}", "DEMO-PB-NO").sw, q.coil, rail, wire=W)
        groups.append(group)
    return d, document, groups


def _page_groups(result: fr.BuildResult) -> list[set[str]]:
    """The group designations each drawn page holds, for the pages that hold any."""
    model = result.model
    found = [{g.group.value for g in page.groups} for page in layout_of(model, Page).values()]
    return [groups for groups in found if groups]


def _with_sheets(make: Callable[[], tuple[Any, Any, list[Any]]], *calls: tuple[int, ...]) -> fr.BuildResult:
    d, document, groups = make()
    for call in calls:
        fr.layout.sheet(*(groups[i] for i in call))
    return built(d, document)


def _ids(make: Callable[[], tuple[Any, Any, list[Any]]], *calls: tuple[int, ...]) -> list[set[str]]:
    _, _, groups = make()
    return [{groups[i].id.value for i in call} for call in calls]


def _judged(result: Any) -> Counter[str]:
    return Counter(f.code for f in result.findings if f.code in JUDGES)


def _assert_no_rise(plain: Any, sheeted: Any) -> None:
    """No judged count and no text overlap rises with the sheets, and nothing leaves the page."""
    assert _judged(sheeted) <= _judged(plain)
    assert _judged(sheeted)["OUT_OF_PAGE"] == 0
    overlaps = [sum(row.text_overlaps for row in fr.readability(r).pages) for r in (plain, sheeted)]
    assert overlaps[1] <= overlaps[0]


@pytest.mark.rule("SHEET-HINT")
def test_a_judged_finding_that_rises_fails_the_comparison() -> None:
    clean, worse = SimpleNamespace(findings=()), SimpleNamespace(findings=(SimpleNamespace(code="OVERLAP"),))
    with pytest.raises(AssertionError):
        _assert_no_rise(clean, worse)


@pytest.mark.rule("PAGE")
@pytest.mark.parametrize(
    ("make", "calls"),
    [
        pytest.param(_supply_case, tuple((i,) for i in range(6)), marks=pytest.mark.rule("SHEET-HINT"), id="SHEET-HINT"),
        pytest.param(lambda: _strings((3, 3, 3)), ((0, 2), (1,)), id="gathered"),
        pytest.param(lambda: _strings((1, 1)), ((1,),), id="one-of-two"),
        pytest.param(_supply_case, tuple((i,) for i in range(1, 6)), id="supply-on-no-sheet"),
    ],
)
def test_every_page_holds_the_groups_of_one_call(make: Callable[[], Any], calls: tuple[tuple[int, ...], ...]) -> None:
    """UNDO: drop the `forced_break_before=True` of `gather_sheets`."""
    result = _with_sheets(make, *calls)
    wanted = _ids(make, *calls)
    pages = _page_groups(result)
    sheeted = set().union(*wanted)
    assert all(any(page <= call for call in wanted) for page in pages if page & sheeted)
    assert sheeted <= set().union(*pages)
    _assert_no_rise(_with_sheets(make), result)
    assert [f.code for f in result.findings if f.severity is fr.Severity.ERROR] == []


@pytest.mark.rule("SHEET-HINT")
def test_a_title_is_the_title_of_every_page_of_the_run() -> None:
    d, document, groups = _strings((3, 3))
    fr.layout.sheet(*groups, title="Pumps")
    model = built(d, document).model
    assert [page_title(model, p) for p in layout_of(model, Page).values() if p.groups] == ["Pumps"]


@pytest.mark.rule("SHEET-HINT")
def test_no_list_changes_with_the_sheets(tmp_path: Path) -> None:
    """A hint moves blocks and breaks pages only: every list and netlist file is byte-identical."""
    written = []
    for name, result in (("plain", _with_sheets(_supply_case)), ("sheeted", _with_sheets(_supply_case, (1,), (2,)))):
        fr.write(result, tmp_path / name)
        written.append({p.relative_to(tmp_path / name): p.read_bytes() for p in (tmp_path / name).rglob("*.csv")})
    assert written[0]
    assert written[0] == written[1]


@pytest.mark.rule("SHEET-HINT")
def test_a_run_no_page_holds_is_one_warning_naming_the_fix() -> None:
    result = _with_sheets(lambda: _strings((12, 14)), (0, 1))
    (found,) = [f for f in result.findings if f.code == "SHEET_OVERFLOWS"]
    assert found.severity is fr.Severity.WARNING
    assert "=P1 and =P2 do not fit one page (pages " in found.message
    assert "name fewer groups in the call" in found.message


@pytest.mark.rule("SHEET-HINT")
def test_a_sheeted_group_that_draws_nothing_is_one_error() -> None:
    d, document, _ = _strings((2,))
    with d.group("P9", "Empty") as empty:
        pass
    fr.layout.sheet(empty)
    result = built(d, document)
    expect_codes(result, "SHEET_GROUP_DRAWS_NOTHING")
    (found,) = [f for f in result.findings if f.code == "SHEET_GROUP_DRAWS_NOTHING"]
    assert found.severity is fr.Severity.ERROR
    assert "=P9" in found.message
    assert "drop the call" in found.message


@pytest.mark.rule("SHEET-HINT")
def test_no_group_a_non_group_and_a_second_call_are_refused() -> None:
    d, _, (p1, p2) = _strings((1, 1))
    with pytest.raises(fr.AuthorError, match="needs at least one group"):
        d._engine.sheet()
    with pytest.raises(fr.AuthorError, match=r"e\.g\. fr\.layout\.sheet\("):
        fr.layout.sheet(d.device("K9", "DEMO-RLY-2CO-24"))
    with pytest.raises(fr.AuthorError, match=r"=P1 is given twice"):
        fr.layout.sheet(p1, p1)
    fr.layout.sheet(p1)
    with pytest.raises(fr.AuthorError, match=r"=P1 is given twice, first at .*test_sheet_hint\.py:\d+, again at .*test_sheet_hint\.py:\d+"):
        fr.layout.sheet(p2, p1)


@pytest.mark.rule("SHEET-HINT")
@pytest.mark.parametrize("calls", [((2,), (4,)), ((0, 1, 2, 3, 4, 5),)], ids=["two-apart", "all-in-one"])
def test_groups_that_share_rails_build_with_sheets(calls: tuple[tuple[int, ...], ...]) -> None:
    """R6595: the cut behind the sheets must not raise on a rail that fans over the groups."""
    result = _with_sheets(_supply_case, *calls)
    _assert_no_rise(_with_sheets(_supply_case), result)
    assert [f.code for f in result.findings if f.severity is fr.Severity.ERROR] == []
