"""Field case: a strip terminal wired in series between two pins of black boxes, or of one box.
The bug: the terminal hung from the wire between the pins as a branch, so both conductors seemed to leave one pin.
Fixed by designer R6506 (SERIES-TERMINAL-BOX-PINS): the terminal stands on the wire."""

import fransys as fr
import pytest
from _drawn_pages import drawn_pages
from _model_build_cover import unit_document
from fransys.colours import BU


def _build(*, same_box: bool) -> fr.BuildResult:
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    with d.group("W", "Cards"):
        a1 = d.device("A1", None, terminals=("1", "2", "3", "4"), external=True)
        far = a1["2"] if same_box else d.device("A2", None, terminals=("1", "2"), external=True)["1"]
        t = d.terminal_strip("X1", "DEMO-TB-2.5").run("S", 1)
        fr.series(a1["1"], t[1], wire=(BU, 0.5))
        fr.series(t[1], far, wire=(BU, 0.5))
    return fr.build(d, unit_document(cab))


@pytest.mark.parametrize("same_box", [False, True], ids=["two-boxes", "one-box-two-pins"])
def test_the_terminal_takes_both_conductors_and_the_wire_has_no_dot(*, same_box: bool) -> None:
    (page,) = [d for d in drawn_pages(_build(same_box=same_box).model).values() if d.wires]
    (box,) = [s.outline for s in page.symbols if s.key == "terminal" and s.outline]
    ends = [p for w in page.wires for p in (w.points[0], w.points[-1])]
    landings = [(x, y) for x, y in ends if box.x <= x <= box.x + box.w and box.y <= y <= box.y + box.h]
    keys = {s.key for s in page.symbols}
    assert ("junction-dot" in keys, len(set(landings)), {k for k in keys if k.startswith("reference-")}) == (False, 2, set())
