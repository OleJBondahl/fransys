"""R7508: a cable's name stands only beside wire on the way between the two ends of one of its cores, also where three cables
leave one bus one by one."""

from dataclasses import replace

import fransys as fr
from _names_on_cores import off_their_cores

from fransys_layout.core import Box


def test_each_name_stands_beside_its_own_core_where_cables_leave_a_bus() -> None:
    d = fr.design("demo_parts")
    d.project(title="Cable bus", number="P-1", customer="Example Co", revision=1, author="XX")
    d.revision(1, date="2026-01-01", text="first", created="AB")
    x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 1)
    for k, tag in enumerate(("X2", "X3", "X4")):
        far = d.terminal_strip(tag, "DEMO-TB-2.5", 1)
        cable = d.cable(f"W{k + 1}", "DEMO-CBL-2X2X0.75-SP", length_m=1)
        cable.core(1, x1[1].inner if k == 2 else x1[1], far[1])
    result = fr.build(d, fr.document("system", None, pages=(fr.PageKind.SCHEMATIC,)))
    assert sorted(t.text for d in result.drawings.values() for t in d.texts if t.text.startswith("-W")) == ["-W1", "-W2", "-W3"]
    assert not [*off_their_cores(result.model, result.drawings)]
    # the check can fail: at the last drop, only the cable that goes there stands on its own core
    (page, drawing) = next(iter(result.drawings.items()))
    right, top = max(x for w in drawing.wires for x, _ in w.points), min(y for w in drawing.wires for _, y in w.points)
    at_last = tuple(replace(t, box=Box(right - 16, top + 1, 8, 6), turned=True) for t in drawing.texts)
    assert len([*off_their_cores(result.model, {page: replace(drawing, texts=at_last)})]) == 2
