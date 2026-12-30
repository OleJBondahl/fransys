"""`fr.layout.sheet(*groups)`: the named groups stand on a run of pages of their own (SHEET-HINT)."""

from collections import Counter
from types import SimpleNamespace
from typing import Any, NamedTuple
lazy from collections.abc import Callable
lazy from pathlib import Path

import fransys as fr
import pytest
from _expected_codes import expect_codes
from _factory import built
from _model_build_cover import cabinet_document
from fransys.colours import BU

from fransys_model.derive import page_title
from fransys_model.layout import Membership, Page, layout_of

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
                fr.series(getattr(g.output, "+"), k.co_1[11], wire=W)
                fr.series(k.co_1[14], h.lamp[1], wire=W)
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
    found = [{g.group.value for g in page.groups} for page in sorted(layout_of(model, Page).values(), key=lambda p: p.number)]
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
    result = _with_sheets(lambda: _strings((20, 22)), (0, 1))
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


def _fed(shape: str, first: list[Any] | None = None) -> tuple[Any, Any, list[Any]]:
    """P1-P3 on one wired supply: `bus` lamps straight across it, `driven` the supply drawn in P1; `cross` feeds a P2 lamp by a P1 contact."""
    d, document = _design()
    psu = None if shape == "driven" else d.device("G1", "DEMO-PSU-24")
    cross: Any = None
    groups, first = [], [] if first is None else first
    for n in (1, 2, 3):
        with d.group(f"P{n}", f"Pump {n}") as group:
            psu = psu or d.device("G1", "DEMO-PSU-24")
            plus, minus = getattr(psu.output, "+"), getattr(psu.output, "-")
            h = d.device(f"H{n}", "DEMO-LAMP-24")
            if shape == "bus":
                fr.series(plus, h.lamp, minus, wire=W)
            else:
                k, s = d.device(f"K{n}", "DEMO-RLY-2CO-24"), d.device(f"S{n}", "DEMO-PB-NO")
                fr.series(plus, s.sw, k.coil, minus, wire=W)
                fr.series(plus, k.co_1[11], wire=W)
                fr.series(k.co_1[14], h.lamp, minus, wire=W)
                first += [k.co_2, k.coil, k.co_1, s.sw, h.lamp] if n == 1 else []
            cross = d.device("H9", "DEMO-LAMP-24") if shape == "cross" and n == 2 else cross
        groups.append(group)
    if shape == "cross":  # wired outside every group, so the P1 contact stays P1's
        fr.series(plus, first[0][21], wire=W)
        fr.series(first[0][24], cross.lamp, minus, wire=W)
    fr.layout.order(*groups)
    return d, document, groups


@pytest.mark.rule("SHEET-HINT")
@pytest.mark.parametrize(("shape", "calls"), [("series", (0, 1, 2)), ("bus", (0, 1, 2)), ("driven", (0, 1, 2)), ("bus", (1,))])
def test_a_wired_supply_puts_no_group_on_another_calls_page(shape: str, calls: tuple[int, ...]) -> None:
    """UNDO: drop `env.sheet` from `_fan_node`, the sheet call from the fold key of `_parallel_groups`, or from `_host`."""
    result = _with_sheets(lambda: _fed(shape), *((i,) for i in calls))
    wanted = set().union(*_ids(lambda: _fed(shape), calls))
    assert all(len(page) == 1 for page in _page_groups(result) if page & wanted)
    assert "CONNECTION_NOT_DRAWN" not in _judged(result)
    grouped = [bool(p.groups) for p in sorted(layout_of(result.model, Page).values(), key=lambda p: p.number)]
    assert grouped == sorted(grouped, reverse=True)  # loose parts stand after the sheets


@pytest.mark.rule("SHEET-HINT")
def test_a_crossing_circuit_is_the_only_foreign_thing_on_its_page() -> None:
    first: list[Any] = []
    model = _with_sheets(lambda: _fed("cross", first), (0,), (1,), (2,)).model
    (mixed,) = [p for p in layout_of(model, Page).values() if len(p.groups) > 1]
    assert {g.group.value for g in mixed.groups} == _ids(lambda: _fed("cross"), (0, 1))[0]
    drawn = {m.function for m in layout_of(model, Membership).values() if m.page == mixed.id}
    assert drawn & {f.id for f in first} == {first[0].id}


@pytest.mark.rule("SHEET-HINT")
def test_a_parallel_branch_inside_a_series_column_stays_whole() -> None:
    d, document = _design()
    g = d.device("G1", "DEMO-PSU-24")
    with d.group("P1", "Pump 1") as p1:
        stop, s, k = d.device("S0", "DEMO-PB-NC"), d.device("S1", "DEMO-PB-NO"), d.device("K1", "DEMO-RLY-2CO-24")
    with d.group("P2", "Pump 2") as p2:
        s2, h = d.device("S2", "DEMO-PB-NO"), d.device("H2", "DEMO-LAMP-24")
    fr.series(getattr(g.output, "+"), stop.sw, fr.parallel(s.sw, s2.sw), k.coil, getattr(g.output, "-"), wire=W)
    fr.series(getattr(g.output, "+"), h.lamp, getattr(g.output, "-"), wire=W)
    fr.layout.sheet(p1)
    fr.layout.sheet(p2)
    result = built(d, document)
    assert [len(page) for page in _page_groups(result)] == [2, 1]
    assert "CONNECTION_NOT_DRAWN" not in _judged(result)


class _Jacks(NamedTuple):
    J1: fr.Device
    J2: fr.Device


@fr.unit("demo-plugged-board", revision=1, interface_version=1, date="2026-12-30", text="First", by="XX")
def _plugged_board(u: fr.Design) -> _Jacks:
    return _Jacks(*(u.device(f"J{n}", "DEMO-CONN-4P", interface=True) for n in (1, 2)))


@pytest.mark.rule("SHEET-HINT")
@pytest.mark.parametrize("calls", [((0,),), ((0, 1),), ((0,), (1,))], ids=["one", "first", "each"])
def test_a_sheet_holds_the_inner_connector_that_touches_its_plug(calls: tuple[tuple[int, ...], ...]) -> None:
    """R7517: the connector of a nested unit is in no group, so it stands on the sheet of the plug mated to it."""
    d, document = _design()
    board = d.add(_plugged_board, "U1")
    groups = []
    for n, jack in enumerate(board, 1):
        with d.group(f"P{n}", f"Pump {n}") as group:
            h, plug, g = d.device(f"H{n}", "DEMO-LAMP-24"), d.device(f"P{n}", "DEMO-HSG-4F"), d.device(f"G{n}", "DEMO-PSU-24")
            fr.series(getattr(g.output, "+"), plug.x1[1], wire=W)
            fr.series(h.lamp[1], plug.x1[1], wire=W)
            fr.series(h.lamp[2], plug.x1[2], wire=W)
            fr.series(plug.x1[2], getattr(g.output, "-"), wire=W)
        fr.mate(jack, plug)
        groups.append(group)
    for call in calls:
        fr.layout.sheet(*(groups[i] for i in call))
    result = fr.build(d, document, fr.document("board", "demo-plugged-board", pages=(fr.PageKind.SCHEMATIC,)))
    assert [f.message for f in result.findings if f.severity is fr.Severity.ERROR] == []


@pytest.mark.rule("SHEET-HINT")
def test_a_sheet_its_recut_holds_on_one_page_still_builds() -> None:
    """R7517: a terminal copied for a two-page cut leaves no page plan once the sheet fits one page, so the first layout stands."""
    d, document = _design()
    board = d.add(_plugged_board, "U1")
    g1, g2 = d.device("G1", "DEMO-PSU-24"), d.device("G2", "DEMO-PSU-24")  # in no group, wired to both
    bus, control = ((getattr(g.output, "+"), getattr(g.output, "-")) for g in (g1, g2))
    strip = d.terminal_strip("X0", "DEMO-TB-2.5", 4)
    groups = []
    for n, jack in enumerate(board, 1):
        with d.group(f"P{n}", f"String {n}") as group:
            fuses = [d.device(f"F{n}{i}", "DEMO-FUSE-DC-160") for i in (1, 2)]
            relays = [d.device(f"K{n}{i}", "DEMO-RLY-2CO-24") for i in (1, 2)]
            a, plug = d.device(f"A{n}", "DEMO-CTRL-20P"), d.device(f"P{n}", "DEMO-HSG-4F")
            detectors = [d.device(f"B{n}{i}", "DEMO-GAS-DETECTOR") for i in (1, 2)]
            s = [getattr(getattr(a, f"s{i}"), f"SIGNAL_CHANNEL_{i:02d}") for i in range(1, 11)]
            for rail, fuse, relay in zip(bus, fuses, relays, strict=True):
                fr.series(rail, fuse.element[1], wire=W)
                fr.series(fuse.element[2], relay.co_1[11], wire=W)
            tp, tm = strip[2 * n - 1], strip[2 * n]
            fr.series(control[0], tp, wire=W)
            fr.series(tm, control[1], wire=W)
            fr.series(tp, getattr(a.supply, "+"), wire=W)
            fr.series(getattr(a.supply, "-"), tm, wire=W)
            for channel, relay in zip(s[:2], relays, strict=True):
                fr.series(channel, relay.coil.A1, wire=W)
                fr.series(relay.coil.A2, tm, wire=W)
            for i, detector in zip((2, 4), detectors, strict=True):
                fr.series(tp, detector.supply[1], wire=W)
                fr.series(detector.supply[2], tm, wire=W)
                fr.series(detector.signal[3], s[i], wire=W)
                fr.series(detector.signal[4], s[i + 1], wire=W)
            for i in range(1, 5):
                fr.series(s[5 + i], plug.x1[i], wire=(BU, 0.25))
        fr.mate(jack, plug)
        groups.append(group)
    for group in groups:
        fr.layout.sheet(group)
    result = fr.build(d, document, fr.document("board", "demo-plugged-board", pages=(fr.PageKind.SCHEMATIC,)))
    assert [f.message for f in result.findings if f.severity is fr.Severity.ERROR] == []
