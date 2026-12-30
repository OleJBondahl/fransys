"""The bug: a plug closing a ring, a third end on an end net, a closed loop or a mid tap made a series string a staircase.

Two-net boxes in series stand as a run whatever the run's ends wire (R6669)."""

from itertools import pairwise

import fransys as fr
import pytest
from _drawn_pages import drawn_pages
from _model_build_cover import cabinet_document, error_messages

from electrical_symbols import LIBRARY
from fransys_layout.drawing import port_points

CHAIN = 4


CASES = ["one plug", "two plugs", "three-end nets", "closed loop", "mid tap"]


def _design(case: str) -> tuple[fr.Design, fr.Draft]:
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    d.project(title="String", number="S-1", customer="Example Co", revision=1, author="XX")
    d.revision(1, date="2026-12-22", text="First issue", created="XX")
    with d.group("STR", "String"):
        cells = [d.device(f"G{i}", "DEMO-CELL-3V6") for i in range(1, CHAIN + 1)]
        for a, b in pairwise(cells):
            fr.series(getattr(a.cell, "+"), getattr(b.cell, "-"), wire=fr.BUSBAR)
        first, last = getattr(cells[0].cell, "-"), getattr(cells[-1].cell, "+")
        if case == "closed loop":
            fr.series(last, first, wire=fr.BUSBAR)
        else:
            plug = d.device("P1", "DEMO-HSG-4F")
            other = d.device("P2", "DEMO-HSG-4F") if case == "two plugs" else plug
            d.cable("W1", "DEMO-CBL-3X0.34", length_m=1).core(1, first, plug.x1[1])
            d.cable("W2", "DEMO-CBL-3X0.34", length_m=1).core(1, last, other.x1[2])
        if case == "three-end nets":
            sense = d.device("M1", "DEMO-HSG-4F")
            d.cable("W3", "DEMO-CBL-3X0.34", length_m=1).core(1, first, sense.x1[1])
            d.cable("W4", "DEMO-CBL-3X0.34", length_m=1).core(1, last, sense.x1[2])
        if case == "mid tap":
            tap = d.device("T1", "DEMO-HSG-4F")
            d.cable("W5", "DEMO-CBL-3X0.34", length_m=1).core(1, getattr(cells[1].cell, "+"), tap.x1[1])
    return d, cabinet_document(cab)


@pytest.mark.parametrize("case", CASES)
def test_the_chain_stands_as_one_column(case: str) -> None:
    result = fr.build(*_design(case))
    assert error_messages(result) == []
    assert "WIRE_AS_REFERENCE" not in {f.code for f in result.findings}  # a cable name gives way to a wire (R6912)
    drawn = [{name: at for at, name in port_points(s, LIBRARY)} for page in drawn_pages(result.model).values() for s in page.symbols]
    tops = [ports["+"] for ports in drawn if "+" in ports]
    assert len(tops) == CHAIN, sorted({n for ports in drawn for n in ports})
    # a mid tap ends one run and starts the next; every other case is one run
    assert len({x for x, _ in tops}) == (2 if case == "mid tap" else 1)
