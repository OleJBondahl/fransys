"""Field case: a wire joins several symbols, and the first one below it stands plumb under the first one above it (owner R6979)."""

import fransys as fr
import pytest
from _drawn_facts import symbol_subjects
from _model_build_cover import unit_document
from fransys.colours import BU

# one series per string: P and M the rails, S a contact, H a lamp, K1 a coil, Kc its contact, X a terminal of X1
CASES = {
    "w1": ("H1", "P S1 X1 H1 M", "S1 K1 M", "P Kc X2"),
    "w1n": ("H1", "P S1 H1 M", "S1 K1 M"),
    "many1": ("K1", "P S1 K1", "P S2 K1", "P S3 K1", "K1 M"),
    "many1rail": ("K1", "X1 S1 K1", "X2 S2 K1", "X3 S3 K1", "K1 M"),
    "many1term": ("H1", "P S1 X1", "P S2 X1", "P S3 X1", "X1 H1 M"),
    "one3": ("H1", "S1 H1 M", "S1 H2 M", "S1 H3 M", "P S1"),
    "one3open": ("H1", "S1 H1 X1", "S1 H2 X2", "S1 H3 X3", "P S1"),
    "one3term": ("H1", "S1 X1 H1 M", "S1 X2 H2 M", "S1 X3 H3 M", "P S1"),
    "midterm": ("S2", "P S1 S2 S4 K1 M", "S1 X1 S3 S4"),
    "t33": ("H1", "P S1 X1 H1 M", "P S2 X1 H2 M", "P S3 X1 H3 M"),
    "mid": ("S3", "P S1 X1 S3 H1 M", "P S2 X1 S4 H2 M"),
}


@pytest.mark.rule("PARALLEL-FIRST-PLUMB")
@pytest.mark.parametrize("case", CASES)
def test_the_first_symbol_below_a_joining_wire_stands_under_the_first_above(case) -> None:
    below, *runs = CASES[case]
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    with d.group("G6", "Supply"):
        live = d.terminal_strip("X10", "DEMO-TB-2.5", 8).run("P", 8, bridged=True, rail=fr.L_PLUS)
        rail = d.terminal_strip("X11", "DEMO-TB-2.5", 8).run("M", 8, bridged=True, rail=fr.M)
        d.dc_supply("S", plus=live[1], minus=rail[1], voltage=24)
    with d.group("G1", "Case"):
        strip = d.terminal_strip("X1", "DEMO-TB-2.5", 3)
        relay = d.device("K1", "DEMO-RLY-2CO-24")
        at = {"P": live, "M": rail, "K1": relay.coil, "Kc": relay.co_1.make, "X1": strip[1], "X2": strip[2], "X3": strip[3]}
        for name in dict.fromkeys(t for run in runs for t in run.split() if t[0] in "SH"):
            device = d.device(name, "DEMO-PB-NO" if name[0] == "S" else "DEMO-LAMP-24")
            at[name] = device.sw if name[0] == "S" else device.lamp
        for run in runs:
            fr.series(*(at[t] for t in run.split()), wire=(BU, 0.5))
    drawn = {s.tag: s for s in symbol_subjects(fr.build(d, unit_document(cab)).model)}

    assert (drawn[below].page, drawn[below].x) == (drawn["S1"].page, drawn["S1"].x)
    assert drawn[below].y > drawn["S1"].y
    further = [drawn[t].x for t in ("S1", "S2", "S3") if t in drawn and drawn[t].y == drawn["S1"].y]
    assert further == sorted(set(further))
