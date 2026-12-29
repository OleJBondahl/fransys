"""Field case: devices under each other (two branches, a switch over a contact over a coil, two boxes) each name their own symbol.
The bug: a corner spot stood above or below the body, so -Q1's name stood beside the breaker and -F1's beside the contactor.
Fixed by R6618 and R6643 (LABEL-LADDER): a device's level corner spots, left or right of its body, come first."""

import contextlib
import functools
import math
from typing import TYPE_CHECKING, Any

import fransys as fr
import pytest
from _drawn_pages import drawn_pages
from _field_designs import fc_design
from _model_build_cover import cabinet_document
from fransys.colours import BK

if TYPE_CHECKING:
    from collections.abc import Callable

    from fransys_layout.core import Box
    from fransys_layout.drawing import Drawing

BRANCHES = 2
WIRE = (BK, 1.5)
PHASES = ((1, 2), (3, 4), (5, 6))


def _branches(d: fr.Design, *, ordered: bool) -> None:
    groups = []
    with d.group("SUP", "Supply") as g:
        supply = d.device("X1", "DEMO-MCB-3P")
        groups.append(g)
    for n in range(1, BRANCHES + 1):
        with d.group(f"P{n}", f"Branch {n}") as g:
            breaker = d.device(f"F{n}", "DEMO-MCB-3P")
            contactor = d.device(f"Q{n}", "DEMO-CTR-3P-24")
            for into, out in PHASES:
                fr.series(supply.element[out], breaker.element[into], wire=WIRE)
                fr.series(breaker.element[out], contactor.main[into], wire=WIRE)
            groups.append(g)
    if ordered:
        fr.layout.order(*groups)


def _rails(d: fr.Design) -> tuple[Any, Any]:
    live = d.terminal_strip("X1", "DEMO-TB-2.5", 2).run("P", 2, bridged=True, rail=fr.L_PLUS)
    zero = d.terminal_strip("X2", "DEMO-TB-2.5", 2).run("M", 2, bridged=True, rail=fr.M)
    d.dc_supply("24VDC", plus=live[1], minus=zero[1], voltage=24)
    return live, zero


def _column(d: fr.Design) -> None:
    live, zero = _rails(d)
    contactor, relay = d.device("Q1", "DEMO-CTR-3P-24"), d.device("K1", "DEMO-RLY-2CO-24")
    switch = d.device("S1", "DEMO-PB-NO", external=True)
    fr.series(live[2], switch.sw, contactor.aux, relay.coil, zero[2], wire=WIRE)


def _boxes(d: fr.Design) -> None:
    live, zero = _rails(d)
    detector, card = d.device("B1", "DEMO-GAS-DETECTOR"), d.device("A1", "DEMO-PLC-DI-2")
    field = d.terminal_strip("X3", "DEMO-TB-2.5", 2)
    fr.series(live[2], detector.supply[1], wire=WIRE)
    fr.series(detector.supply[2], zero[2], wire=WIRE)
    fr.series(detector.signal[3], card.di_1[1], wire=WIRE)
    fr.series(card.di_2[2], field[1], wire=WIRE)


CASES = {
    "plain": (functools.partial(_branches, ordered=False), {"-F1", "-F2", "-Q1", "-Q2"}),
    "ordered": (functools.partial(_branches, ordered=True), {"-F1", "-F2", "-Q1", "-Q2"}),
    "column": (_column, {"-S1", "-Q1", "-K1"}),
    "boxes": (_boxes, {"-A1", "-B1"}),
}


def _pages(draw: Callable[[fr.Design], None]) -> list[Drawing]:
    d = fc_design("Tags", location="CAB", date="2026-10-02")
    cabinet = d.location("CAB", "Cabinet")
    with d.group("G0", "Circuit") if draw in (_column, _boxes) else contextlib.nullcontext():
        draw(d)
    return list(drawn_pages(fr.build(d, cabinet_document(cabinet)).model).values())


def _gap(a: Box, b: Box) -> float:
    dx = max(b.x - (a.x + a.w), a.x - (b.x + b.w), 0)
    dy = max(b.y - (a.y + a.h), a.y - (b.y + b.h), 0)
    return math.hypot(dx, dy)


@pytest.mark.parametrize("case", CASES)
def test_each_device_name_is_nearest_its_own_symbol(case: str) -> None:
    """No other device's body is nearer a device's name than its own, and the name stands level with its own."""
    draw, expected = CASES[case]
    seen, wrong = set(), []
    for page in _pages(draw):
        bodies = {s.id: s.outline for s in page.symbols if s.outline}
        names = {t.owner: t.text for t in page.texts if t.kind == "TAG" and t.owner in bodies and t.text in expected}
        for t in (t for t in page.texts if t.kind == "TAG" and t.owner and t.owner in names):
            seen.add(t.text)
            own = bodies[str(t.owner)]
            level = own.y < t.box.y + t.box.h / 2 < own.y + own.h
            nearer = [names[o] for o, b in bodies.items() if o in names and names[o] != t.text and _gap(t.box, b) < _gap(t.box, own)]
            if nearer or not level:
                wrong.append((t.text, nearer, level))
    assert seen == expected
    assert not wrong
