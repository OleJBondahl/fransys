"""The bug: a plug drawn as a box closed a series chain of two-pole boxes into a ring, so no device stood in a column.

A connector box joins no two pins (R5572): a net to it is no hop, and its end is an attachment of the column."""

from itertools import pairwise

import fransys as fr
import pytest
from _drawn_pages import drawn_pages
from _model_build_cover import cabinet_document, error_messages

from electrical_symbols import LIBRARY
from fransys_layout.drawing import port_points

CHAIN = 4


def _design(plugs: int) -> tuple[fr.Design, fr.Draft]:
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    d.project(title="String", number="S-1", customer="Example Co", revision=1, author="XX")
    d.revision(1, date="2026-12-22", text="First issue", created="XX")
    with d.group("STR", "String"):
        cells = [d.device(f"G{i}", "DEMO-CELL-3V6") for i in range(1, CHAIN + 1)]
        for a, b in pairwise(cells):
            fr.series(getattr(a.cell, "+"), getattr(b.cell, "-"), wire=fr.BUSBAR)
        ends = [d.device(f"P{i}", "DEMO-HSG-4F") for i in range(1, plugs + 1)]
        d.cable("W1", "DEMO-CBL-3X0.34", length_m=1).core(1, getattr(cells[0].cell, "-"), ends[0].x1[1])
        d.cable("W2", "DEMO-CBL-3X0.34", length_m=1).core(1, getattr(cells[-1].cell, "+"), ends[-1].x1[2])
    return d, cabinet_document(cab)


@pytest.mark.parametrize("plugs", [1, 2])
def test_the_chain_stands_as_one_column(plugs: int) -> None:
    result = fr.build(*_design(plugs))
    assert error_messages(result) == []
    drawn = [{name: at for at, name in port_points(s, LIBRARY)} for page in drawn_pages(result.model).values() for s in page.symbols]
    tops = [ports["+"] for ports in drawn if "+" in ports]
    assert len(tops) == CHAIN, sorted({n for ports in drawn for n in ports})
    assert len({x for x, _ in tops}) == 1
