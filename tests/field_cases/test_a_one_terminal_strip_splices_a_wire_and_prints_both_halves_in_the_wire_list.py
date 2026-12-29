"""Field case: an inline splice is a one-terminal strip off any rail (R5324; no bug).
Both wires of the splice print in the wire list and the strip prints in the terminal list."""

import fransys as fr
from fransys.colours import RD

from fransys_model.derive import terminal_rows, wire_rows
from fransys_model.vocab.tables import items


def test_a_one_terminal_strip_prints_both_wires_and_its_one_terminal() -> None:
    d = fr.design("demo_parts")
    psu, h1 = d.device("TC1", "DEMO-PSU-24-PM"), d.device("H1", "DEMO-LAMP-24")
    s1 = d.terminal_strip("X1", "DEMO-TB-2.5").run("S1", 1)
    fr.series(psu.output.P, s1[1].inner, wire=(RD, 1.5))
    fr.series(s1[1].outer, h1.lamp[1], wire=(RD, 1.5))
    fr.series(h1.lamp[2], psu.output.M, wire=(RD, 1.5))
    model = fr.build(d).model
    assert {frozenset((r.from_, r.to)) for r in wire_rows(model)} >= {frozenset(("-X1:S1:1", "-TC1:P")), frozenset(("-X1:S1:1", "-H1:1"))}
    (strip,) = (i.id for i in items(model).values() if i.tag is not None and i.tag.text == "X1")
    (row,) = terminal_rows(model, strip)
    assert (row.internal_ends, row.external_ends) == (("-TC1:P",), ("-H1:1",))
