"""Field case: three strips' terminals side by side under a breaker, one wire each, each name its own terminal.
The bug: the first free corner is the top left one, which for a wide name lies over the terminal on the left.
Four terminals a pitch apart over a motor have no flat spot of their own, so room is kept in their column (R7164)."""

from dataclasses import replace
from importlib import import_module

import fransys as fr
import pytest
from _drawn_pages import drawn_pages
from _field_designs import fc_design
from _model_build_cover import cabinet_document
from fransys.colours import BK


def _off(a, b):
    return (2 * a.x + a.w - 2 * b.x - b.w) ** 2 + (2 * a.y + a.h - 2 * b.y - b.h) ** 2


def _built():
    d = fc_design("Names", location="CAB", date="2026-10-02")
    cabinet = d.location("CAB", "Cabinet")
    terminals = [d.terminal_strip(tag, "DEMO-TB-2.5", 1) for tag in ("X1", "X2", "X3")]
    with d.group("G0", "Feeder"):
        breaker = d.device("Q1", "DEMO-MCB-3P")
        for pole, strip in zip(("2", "4", "6"), terminals, strict=True):
            fr.series(breaker.element[int(pole)], strip[1].inner, wire=(BK, 1.5))
    result = fr.build(d, cabinet_document(cabinet))
    return result, tuple(drawn_pages(result.model).values()), len(terminals)


def _over_a_motor():
    d = fc_design("Names", location="CAB", date="2026-10-02")
    cabinet = d.location("CAB", "Cabinet")
    strip = d.terminal_strip("X1", "DEMO-TB-2.5", 3, pe="DEMO-TB-PE-2.5")
    with d.group("G0", "Motor"):
        fr.series(strip, d.device("M1", "DEMO-MOTOR-4KW").motor, wire=(BK, 1.5))
    result = fr.build(d, cabinet_document(cabinet))
    return result, tuple(drawn_pages(result.model).values()), 3


@pytest.mark.parametrize("built", [_built, _over_a_motor], ids=["under-a-breaker", "over-a-motor"])
def test_each_terminal_name_is_nearest_its_own_terminal(built) -> None:
    _, pages, terminals = built()
    seen, wrong = 0, []
    for page in pages:
        bodies = {str(s.id): s.outline for s in page.symbols if s.outline and "terminal" in str(s.key)}
        for t in (t for t in page.texts if t.kind == "TAG" and str(t.owner) in bodies):
            seen += 1
            own = bodies[str(t.owner)]
            if any(_off(t.box, b) < _off(t.box, own) for b in bodies.values()):
                wrong.append(t.text)
    assert seen == terminals
    assert not wrong


def test_the_move_changes_label_places_and_nothing_else(monkeypatch) -> None:
    annex = import_module("fransys_layout.core.annex")
    first = annex._first  # without the first placement's own preference (R7164), so the move has a label to move here
    monkeypatch.setattr(annex, "_first", lambda *at: first(*at[:3]))
    moved, moved_pages, _ = _built()
    monkeypatch.setattr(import_module("fransys_layout.core.solve"), "reseated", lambda *at: at[-1].routes.labels)
    stood, stood_pages, _ = _built()
    assert moved.findings == stood.findings
    for a, b in zip(moved_pages, stood_pages, strict=True):
        assert replace(a, texts=()) == replace(b, texts=())
        here, there = ([replace(t, box=None, anchor="NW", turned=False) for t in p.texts] for p in (a, b))  # all of these say its place
        assert here == there
    assert moved_pages != stood_pages
