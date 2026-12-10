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
            lamp = d.device("R1", "DEMO-LAMP-24")
        for a, b in pairwise(mods):
            fr.series(a.pwr["plus"], b.pwr["minus"], wire=(RD, 1.0))
            for pin in "1234":
                fr.series(a.OUT[pin], b.IN[pin], wire=(BK, 0.5))
        fr.series(mods[0].pwr["minus"], lamp["1"], wire=(BK, 1.0))
        fr.series(mods[-1].pwr["plus"], lamp["2"], wire=(RD, 1.0))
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
        fr.series(run_a[1].inner, fuses[0].element["1"], wire=(RD, 1.0))
        fr.series(fuses[-1].element["2"], run_b[1].inner, wire=(RD, 1.0))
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
            tables["item"][tables["function"][p.function].item].tag,
            tables["function"][p.function].name,
        )
        for pid, p in tables["port"].items()
    }


@pytest.fixture(scope="module")
def placed(chain) -> list[tuple[int, int, int, int, str]]:
    """Every drawn module symbol as (sheet, x, y, module number, its first port's value)."""
    facts = _port_facts(chain.model)
    number = {pid: p.number for pid, p in chain.model.tables["layout.page"].items()}
    rows: list[tuple[int, int, int, int, str]] = []
    for pid, drawing in chain.drawings.items():
        for s in drawing.symbols:
            match = _MODULE.match(facts[s.ports[0]][0]) if s.ports else None
            if match and not s.key.startswith("marker"):
                rows.append((number[pid], s.x, s.y, int(match[1]), s.ports[0]))
    return rows


def _sheets_of(placed: list[tuple[int, int, int, int, str]], module: int) -> set[int]:
    return {sheet for sheet, _, _, m, _ in placed if m == module}


def _series_path(model) -> list[int]:
    """The modules along the series path from the top: each hop wires a module's plus to the next one's minus.

    Minus faces south and plus north on every module, so a hop's minus-side module stands above its plus-side one (pin facing).
    The top is the module no hop puts above; the walk goes down through each module's plus.
    """
    tables: Any = model.tables
    pins = {
        pid: (int(m[1]), port.name)
        for pid, port in tables["port"].items()
        if tables["function"][port.function].name == "pwr" and (m := _MODULE.match(tables["item"][tables["function"][port.function].item].tag))
    }
    below: dict[int, int] = {}
    for c in tables["conductor"].values():
        if c.a in pins and c.b in pins:
            (ma, na), (mb, nb) = pins[c.a], pins[c.b]
            plus, minus = (ma, mb) if (na, nb) == ("plus", "minus") else (mb, ma)
            below[minus] = plus
    top = ({m for m, _ in pins.values()} - set(below.values())).pop()
    path = [top]
    while path[-1] in below:
        path.append(below[path[-1]])
    return path


def test_the_series_draws_in_path_order_in_one_column(chain) -> None:
    """The series path order, not designation order: each module's box, sheet by sheet, column top down, is D18..D1 (CHAIN-COLUMN)."""
    facts = _port_facts(chain.model)
    number = {pid: p.number for pid, p in chain.model.tables["layout.page"].items()}
    boxes: dict[int, tuple[int, int, int]] = {}
    for pid, drawing in chain.drawings.items():
        for s in drawing.symbols:
            match = _MODULE.match(facts[s.ports[0]][0]) if s.ports and s.key == "generic-box" else None
            if match:
                boxes[int(match[1])] = (number[pid], s.outline.x, s.outline.y)
    path = _series_path(chain.model)
    assert path == list(range(_N, 0, -1))
    assert sorted(boxes, key=lambda m: boxes[m]) == path


def test_consecutive_modules_share_a_sheet_or_sit_on_adjacent_sheets(placed) -> None:
    gaps = {m: max(abs(a - b) for a in _sheets_of(placed, m) for b in _sheets_of(placed, m + 1)) for m in range(1, _N)}
    assert {m: g for m, g in gaps.items() if g > 1} == {}


def test_each_module_stands_on_one_sheet_in_one_box(placed) -> None:
    spread = {m: sorted(_sheets_of(placed, m)) for m in range(1, _N + 1)}
    assert {m: s for m, s in spread.items() if len(s) > 1} == {}
    boxes = {m: sum(1 for r in placed if r[3] == m) for m in range(1, _N + 1)}
    assert {m: n for m, n in boxes.items() if n != 1} == {}


def test_each_module_box_holds_the_pins_of_all_its_functions(chain) -> None:
    """A3's one box: its pins name the power function and the connectors it wires (P2 bites here).

    The one-box half (a module's pins all drawn in one box) is not checked here.
    The first module wires no IN and the last no OUT: an unwired pin is not drawn (2026-10-13).
    """
    facts = _port_facts(chain.model)
    held: dict[int, set[str]] = defaultdict(set)
    for drawing in chain.drawings.values():
        for s in drawing.symbols:
            for port in s.ports:
                match = _MODULE.match(facts[port][0])
                if match:
                    held[int(match[1])].add(facts[port][1])
    every = {m: {"pwr", "IN", "OUT"} for m in range(1, _N + 1)}
    assert dict(held) == {**every, 1: {"pwr", "OUT"}, _N: {"pwr", "IN"}}


def test_the_chain_draws_on_at_most_two_sheets_and_a_hop_down_a_column_is_a_wire(chain, placed) -> None:
    tables: Any = chain.model.tables
    assert len({r[0] for r in placed}) <= 2
    facts = _port_facts(chain.model)
    spot = {m: (s, x) for s, x, _, m, _ in placed}
    routed = {w.net for d in chain.drawings.values() for w in d.wires}
    marked = {p for d in chain.drawings.values() for s in d.symbols if s.key.startswith("marker") for p in s.ports}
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
    assert checked == 5 * len(hops)  # plus to minus and the four comms pins of each hop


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
