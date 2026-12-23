"""Field case: a long chain in one function block draws in series path order on the sheets.
The bug: each function was its own column, so modules left chain order over sheets and a fuse series ran wider than the page.
Fixed by layout-0215 (LONG-CHAIN), the chain draws its modules in series path order on at most two sheets."""

import re
from collections import defaultdict
from itertools import pairwise
from typing import Any, NamedTuple

import fransys as fr
import pytest
from _model_build_cover import schematic_document
from fransys.colours import BK, RD
from fransys_el.drawn_identity import net_text

from fransys_model.derive import stands

_N = 18
_MODULE = re.compile(r"^D(\d+)$")


class _Cab(NamedTuple):
    pass


def _net(model, port) -> str:
    """The identity text of `port`'s physical net, as a drawn wire names it."""
    return net_text(model, port)


def _chain_result() -> fr.BuildResult:
    @fr.unit("chain-a", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
    def chain_unit(d):
        with d.group("CH", "Chain"):
            mods = [d.device(f"D{i}", "DEMO-MODULE-2P-COM4") for i in range(1, _N + 1)]
            psu = d.device("T1", "DEMO-PSU-24")
        d.dc_supply("S", psu)
        fr.series(psu.output, fr.parallel(*[m.pwr for m in mods]), wire=((RD, 1.0), (BK, 1.0)))  # 24 V and 0 V feed every module in parallel
        for a, b in pairwise(mods):
            for pin in "1234":
                fr.series(getattr(a.OUT, pin), getattr(b.IN, pin), wire=(BK, 0.5))
        return _Cab()

    d = fr.design("demo_parts")
    d.add(chain_unit, "U1")
    return fr.build(d, schematic_document("chain-a"))


def _series_result(n: int) -> fr.BuildResult:
    @fr.unit("chain-b", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
    def series_unit(d):
        with d.group("B1", "Block"):
            strip = d.terminal_strip("X1", "DEMO-TB-2.5")
            run_a, run_b = strip.run("A", 1), strip.run("B", 1)
            _ = run_a[1], run_b[1]
            fuses = [d.device(f"G{i}", "DEMO-FUSE-DC-160") for i in range(1, n + 1)]
        fr.series(*[f.element for f in fuses], wire=(RD, 1.0))
        fr.series(run_a[1].inner, fuses[0].element[1], wire=(RD, 1.0))
        fr.series(fuses[-1].element[2], run_b[1].inner, wire=(RD, 1.0))
        return _Cab()

    d = fr.design("demo_parts")
    d.add(series_unit, "U1")
    return fr.build(d, schematic_document("chain-b"))


@pytest.fixture(scope="module")
def chain() -> fr.BuildResult:
    return _chain_result()


def _port_facts(model) -> dict[str, tuple[str, str]]:
    """Each port's value to (item tag, function name): drawn symbols name their ports by value."""
    tables: Any = model.tables
    return {
        pid.value: (
            tables["item"][tables["function"][p.function].item].tag.text,
            tables["function"][p.function].name,
        )
        for pid, p in tables["port"].items()
    }


@pytest.fixture(scope="module")
def placed(chain) -> list[tuple[int, int, int, int, str]]:
    """Every drawn module symbol as (sheet, x, y, module number, its first port's value); a rail's stand at a pin is no module symbol."""
    facts = _port_facts(chain.model)
    rail = {p.value for p in stands(chain.model)}
    number = {pid: p.number for pid, p in chain.model.tables["layout.page"].items()}
    rows: list[tuple[int, int, int, int, str]] = []
    for pid, drawing in chain.drawings.items():
        for s in drawing.symbols:
            match = _MODULE.match(facts[s.ports[0]][0]) if s.ports and not set(s.ports) <= rail else None
            if match and not s.key.startswith(("reference-arrow", "reference-box")):
                rows.append((number[pid], s.x, s.y, int(match[1]), s.ports[0]))
    return rows


def _sheets_of(placed: list[tuple[int, int, int, int, str]], module: int) -> set[int]:
    return {sheet for sheet, _, _, m, _ in placed if m == module}


def _series_path(model) -> list[int]:
    """The modules along the comms path from the top: each hop wires a module's OUT to the next one's IN; the power rails join none.

    IN faces north and OUT south on every module (BOX-SIDES, R5673), so a hop's OUT-side module stands above its IN-side one.
    The top is the module no hop puts below another; the walk goes down through each module's OUT.
    """
    tables: Any = model.tables
    fns = tables["function"]
    pins = {
        pid: (int(m[1]), fns[port.function].name)
        for pid, port in tables["port"].items()
        if fns[port.function].name in {"IN", "OUT"} and (m := _MODULE.match(tables["item"][fns[port.function].item].tag.text))
    }
    below: dict[int, int] = {}
    for c in tables["conductor"].values():
        if c.a in pins and c.b in pins:
            (ma, fa), (mb, _) = pins[c.a], pins[c.b]
            out, into = (ma, mb) if fa == "OUT" else (mb, ma)
            below[out] = into
    top = (set(below) - set(below.values())).pop()
    path = [top]
    while path[-1] in below:
        path.append(below[path[-1]])
    return path


def test_the_series_draws_in_path_order_in_one_column(chain) -> None:
    """The comms path order, not designation order: each module's box, sheet by sheet, column top down, is D1..D18 (CHAIN-COLUMN).

    A column is the boxes of one sheet whose x spans overlap: the top box may stand indented (D1 since the parallel feed).
    """
    facts = _port_facts(chain.model)
    number = {pid: p.number for pid, p in chain.model.tables["layout.page"].items()}
    boxes: dict[int, tuple[int, int, int, int]] = {}
    for pid, drawing in chain.drawings.items():
        for s in drawing.symbols:
            match = _MODULE.match(facts[s.ports[0]][0]) if s.ports and s.key == "generic-box" else None
            if match:
                boxes[int(match[1])] = (number[pid], s.outline.x, s.outline.y, s.outline.w)
    columns: list[tuple[int, int, int]] = []
    for page, x, _, w in sorted(boxes.values()):
        if columns and columns[-1][0] == page and x < columns[-1][2]:
            columns[-1] = (page, columns[-1][1], max(columns[-1][2], x + w))
        else:
            columns.append((page, x, x + w))
    column = {m: next(i for i, (p, lo, hi) in enumerate(columns) if p == b[0] and lo <= b[1] < hi) for m, b in boxes.items()}
    path = _series_path(chain.model)
    assert path == list(range(1, _N + 1))
    assert len(columns) > 1
    assert sorted(boxes, key=lambda m: (column[m], boxes[m][2])) == path


def test_consecutive_modules_share_a_sheet_or_sit_on_adjacent_sheets(placed) -> None:
    gaps = {m: max(abs(a - b) for a in _sheets_of(placed, m) for b in _sheets_of(placed, m + 1)) for m in range(1, _N)}
    assert {m: g for m, g in gaps.items() if g > 1} == {}


def test_each_module_stands_on_one_sheet_in_one_box(placed) -> None:
    spread = {m: sorted(_sheets_of(placed, m)) for m in range(1, _N + 1)}
    assert {m: s for m, s in spread.items() if len(s) > 1} == {}
    boxes = {m: sum(1 for r in placed if r[3] == m) for m in range(1, _N + 1)}
    assert {m: n for m, n in boxes.items() if n != 1} == {}


def test_each_module_box_holds_the_pins_of_all_its_functions(chain) -> None:
    """A3's one box: its pins name the power function and both connectors, wired or not (P2 bites here).

    The one-box half (a module's pins all drawn in one box) is not checked here.
    A box draws every pin row of its part (R3601 Q5(a)), the first module's IN and the last one's OUT too (R5325).
    """
    facts = _port_facts(chain.model)
    held: dict[int, set[str]] = defaultdict(set)
    modelled: dict[int, set[str]] = defaultdict(set)
    for tag, function in facts.values():
        if match := _MODULE.match(tag):
            modelled[int(match[1])].add(function)
    for drawing in chain.drawings.values():
        for s in drawing.symbols:
            for port in s.ports:
                match = _MODULE.match(facts[port][0])
                if match:
                    held[int(match[1])].add(facts[port][1])
    assert dict(modelled) == {m: {"pwr", "IN", "OUT"} for m in range(1, _N + 1)}
    assert dict(held) == dict(modelled)


def test_the_chain_draws_on_at_most_two_sheets_and_a_hop_down_a_column_is_a_wire(chain, placed) -> None:
    tables: Any = chain.model.tables
    assert len({r[0] for r in placed}) <= 2
    facts = _port_facts(chain.model)
    spot = {m: (s, x) for s, x, _, m, _ in placed}
    routed = {w.net for d in chain.drawings.values() for w in d.wires}
    marked = {p for d in chain.drawings.values() for s in d.symbols if s.key.startswith(("reference-arrow", "reference-box")) for p in s.ports}
    bad, checked = [], 0
    hops = [m for m in range(1, _N) if spot[m] == spot[m + 1]]
    for m in hops:
        ends = {f"D{m}", f"D{m + 1}"}
        for c in tables["conductor"].values():
            if {facts[c.a.value][0], facts[c.b.value][0]} == ends:
                checked += 1
                if _net(chain.model, c.a) not in routed or {c.a.value, c.b.value} & marked:
                    bad.append((m, c.a.value))
    assert bad == []
    assert hops  # the chain stands in columns, so some hops run down one
    assert checked == 6 * len(hops)  # plus, minus and the four comms pins of each hop


def test_every_column_of_the_cut_series_keeps_one_row_pitch() -> None:
    """The fuses of both columns of 18 stand one pitch apart (fixed column spacing)."""
    columns: dict[int, list[int]] = {}
    for drawing in _series_result(18).drawings.values():
        for s in drawing.symbols:
            if s.key == "fuse":
                columns.setdefault(s.x, []).append(s.y)
    pitches = {b - a for ys in columns.values() for a, b in pairwise(sorted(ys))}
    assert len(columns) == 2
    assert len(pitches) == 1, pitches
