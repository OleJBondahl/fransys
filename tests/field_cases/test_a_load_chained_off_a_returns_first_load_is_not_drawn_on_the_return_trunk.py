"""Field case: a load's return wired to another load's pin, that one to a 0 V terminal fed by a supply.
The bug (FAN-TRUNK-MATE): the terminal stood over the pin, so the chained return was drawn on its trunk, or a ring lost a wire.
Fixed by R6476: no terminal stands over a pin that has a second conductor."""

from itertools import pairwise
from typing import TYPE_CHECKING, Any
lazy from collections.abc import Callable

import fransys as fr
import pytest
from _model_build_cover import CABINET_PAGES
from fransys_el import lay_out_core
from fransys_el.drawn_netlist import drawn_netlist

from fransys_model import derive
from fransys_model.derive import port_designation

if TYPE_CHECKING:
    from pathlib import Path


def _lamps(d: fr.Design, n: int) -> tuple[Any, Any, list[Any]]:
    t1 = d.device("T1", "DEMO-PSU-24")
    s1 = d.device("S1", "DEMO-PB-NC")
    lamps = [d.device(f"P{i}", "DEMO-LAMP-24").lamp for i in range(1, n + 1)]
    fr.series(getattr(t1.output, "+"), s1.sw)
    return getattr(t1.output, "-"), s1.sw, lamps


def _parallel(d: fr.Design, n: int, *, ring: bool = False) -> None:
    supply, feed, lamps = _lamps(d, n)
    minus = d.terminal_strip("X1", "DEMO-TB-2.5").run("0V", bridged=True)
    fr.series(supply, minus)
    fr.series(feed, lamps[-1][1])  # by hand from the last lamp: `fr.parallel` starts at the first by designation
    for near, far in pairwise(reversed(lamps)):
        fr.series(near[1], far[1])
        fr.series(near[2], far[2])
    fr.series(lamps[0][2], minus)
    if ring:
        fr.series(lamps[-1][2], supply)


def _two_terminals(d: fr.Design) -> None:
    supply, feed, (p1, p2, p3) = _lamps(d, 3)
    x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 2)
    for pin in (p1[1], p2[1], p3[1]):
        fr.series(feed.B, pin)
    for terminal, pin in ((x1[1], p1[2]), (x1[2], p2[2])):
        fr.series(supply, terminal)
        fr.series(terminal, pin)
    fr.series(p2[2], p3[2])


def _three_pole_chain(d: fr.Design) -> None:
    q1 = d.device("Q1", "DEMO-MCB-3P")
    x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 3)
    k1, k2 = (d.device(tag, "DEMO-CTR-3P-24") for tag in ("K1", "K2"))
    for pole in range(3):
        fr.series(q1.element[2 * pole + 2], x1[pole + 1])
        fr.series(x1[pole + 1], k1.main[2 * pole + 1])
        fr.series(k1.main[2 * pole + 1], k2.main[2 * pole + 1])


_CASES: dict[str, Callable[[fr.Design], None]] = {
    "two-loads": lambda d: _parallel(d, 2),
    "three-loads": lambda d: _parallel(d, 3),
    "two-terminals": _two_terminals,
    "ring": lambda d: _parallel(d, 2, ring=True),
    "three-pole-chain": _three_pole_chain,
}


@pytest.mark.parametrize("wired", _CASES.values(), ids=_CASES.keys())
def test_every_conductor_is_drawn_and_none_that_is_not_there(
    wired: Callable[[fr.Design], None], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    caught: list[Any] = []
    original = lay_out_core.drawn_netlist
    monkeypatch.setattr(lay_out_core, "drawn_netlist", lambda *a: caught.append(a) or original(*a))
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    with d.group("DC", "Control supply"):
        wired(d)
    (tmp_path / "cover.md").write_text("# Cabinet\n", encoding="utf-8")
    result = fr.build(d, fr.document("cab", cab, pages=CABINET_PAGES, cover=tmp_path / "cover.md"))
    assert "INK_WITHOUT_CONDUCTOR" not in {f.code for f in fr.check(result)}
    inked = _inked(caught)
    ends = [(c.a, c.b) for c in derive.conductors(result.model).values()]
    assert [
        (port_designation(result.model, a), port_designation(result.model, b)) for a, b in ends if frozenset((a.value, b.value)) not in inked
    ] == []


def _inked(caught: list[Any]) -> set[frozenset[str]]:
    """Each pair of ports that drawn wires alone join on a page; a port also stands for one the same symbol node holds."""
    pairs: set[frozenset[str]] = set()
    net = drawn_netlist(*caught[-1])
    same: dict[str, set[str]] = {}
    for a, b in net.joins:
        same.setdefault(a.value, {a.value}).add(b.value)
        same.setdefault(b.value, {b.value}).add(a.value)
    for part in net.pages.values():
        piece: dict[Any, frozenset[Any]] = {}
        for edge in part.graph.edges:
            a, b = tuple(edge)
            joined = piece.get(a, frozenset({a})) | piece.get(b, frozenset({b}))
            piece.update(dict.fromkeys(joined, joined))
        ends = {port: piece.get(at, frozenset({at})) for port, at in part.ports.items()}
        for p, q in ((p, q) for p in ends for q in ends if p != q and ends[p] == ends[q]):
            pairs |= {frozenset((x, y)) for x in same.get(p, {p}) for y in same.get(q, {q})}
    return pairs
