"""The guide's high-level-first examples build the wires the text says (GUIDE-HIGH-LEVEL-FIRST)."""

import re

import fransys as fr
from fransys.colours import BK, BU, WH

from fransys_model import derive


def _cols(d) -> frozenset[tuple[str, str, str, str]]:
    """The wires of a design as (from, to, colour, size): what a rewrite must keep."""
    rows = derive.wire_rows(fr.build(d).model)
    return frozenset((r.from_, r.to, r.colour, str(r.cross_section_mm2)) for r in rows)


def test_a_branch_across_several_elements_is_a_second_series():
    """A2: the second series wires S1:NC-K3, K3-K4 and K4-K2:A1 in WH 0.5."""
    d = fr.design("demo_parts")
    dc = d.dc_supply("24VDC", d.device("G1", "DEMO-PSU-24").output)
    s1, s2 = (d.device(t, "DEMO-CTR-BLOCK-1NO1NC") for t in ("S1", "S2"))
    k2, k3, k4 = (d.device(t, "DEMO-CTR-3P-24") for t in ("K2", "K3", "K4"))
    fr.series(dc.plus, s1.brk, s2.make, k2.coil, dc.minus, wire=(BU, 0.75))
    fr.series(s1.brk, k3.aux, k4.aux, k2.coil, wire=(WH, 0.5))
    white = {w[:2] for w in _cols(d) if w[2:] == ("WH", "0.5")}
    assert white == {("-K3:13", "-S1:62"), ("-K3:14", "-K4:13"), ("-K2:A1", "-K4:14")}


def _coils(*, series: bool, lamp_in_series: bool = False, chain_colour=BU):
    """drawing.md's coil chain with its lamp branch: three coils, one lamp, one supply."""
    d = fr.design("demo_parts")
    psu = d.device("G1", "DEMO-PSU-24")
    dc = d.dc_supply("24VDC", psu.output)
    ks = [d.device(f"K{i}", "DEMO-RLY-2CO-24") for i in (1, 2, 3)]
    lamp = d.device("H1", "DEMO-LAMP-24")
    if not series:
        fr.series(getattr(psu.output, "+"), ks[0].coil.A1, wire=(BU, 0.75))
        fr.series(ks[0].coil.A2, ks[1].coil.A1, wire=(BU, 0.75))
        fr.series(ks[1].coil.A2, ks[2].coil.A1, wire=(BU, 0.75))
        fr.series(ks[2].coil.A2, getattr(psu.output, "-"), wire=(BU, 0.75))
    else:
        fr.series(dc.plus, *(k.coil for k in ks), dc.minus, wire=(chain_colour, 0.75))
    if lamp_in_series:
        fr.series(ks[0].coil, lamp.lamp, dc.minus, wire=(BU, 0.75))
    else:
        fr.series(ks[0].coil.A2, lamp.lamp[1], wire=(BU, 0.75))
        fr.series(lamp.lamp[2], getattr(psu.output, "-"), wire=(BU, 0.75))
    return d


def test_the_coil_chain_series_keeps_the_hand_wired_wires():
    assert _cols(_coils(series=True)) == _cols(_coils(series=False))


def test_the_coil_chain_series_differs_when_a_colour_changes():
    """Can fail: a planted one-colour change in the series form is seen by the comparison."""
    assert _cols(_coils(series=True, chain_colour=WH)) != _cols(_coils(series=False))


def test_the_lamp_branch_as_a_series_keeps_the_wires():
    assert _cols(_coils(series=True, lamp_in_series=True)) == _cols(_coils(series=False))


def _fault(*, series: bool):
    """A supply, a fuse and a strip."""
    d = fr.design("demo_parts")
    x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 4)
    f1 = d.device("F1", "DEMO-FUSE-DC-160")
    dc = d.dc_supply("HV", plus=x1[1], minus=x1[2], voltage=24)
    if series:
        fr.series(dc.plus, f1.element, x1, wire=(BK, 1.5))
        fr.series(dc.minus, x1, wire=(BK, 1.5))
    else:
        fr.series(dc.plus.pin, f1.element[1], wire=(BK, 1.5))
        fr.series(f1.element[2], x1[3], wire=(BK, 1.5))
        fr.series(dc.minus.pin, x1[4], wire=(BK, 1.5))
    return d


def test_the_fault_example_series_keeps_the_hand_wired_wires():
    assert _cols(_fault(series=True)) == _cols(_fault(series=False))


def _growing_run(*, series: bool):
    """authoring.md's growing bridged run: three lamps fed from one run."""
    d = fr.design("demo_parts")
    psu = d.device("G1", "DEMO-PSU-24")
    feed = d.terminal_strip("X1", "DEMO-TB-2.5").run("24V", bridged=True)
    back = d.terminal_strip("X2", "DEMO-TB-2.5").run("0V", bridged=True)
    fr.series(getattr(psu.output, "+"), feed, wire=(BU, 0.75))
    fr.series(back, getattr(psu.output, "-"), wire=(BU, 0.75))
    d.dc_supply("24VDC", plus=feed[1], minus=back[1], voltage=24)
    for tag in ("H1", "H2", "H3"):
        lamp = d.device(tag, "DEMO-LAMP-24").lamp
        if series:
            fr.series(feed, lamp, back, wire=(BU, 0.75))
        else:
            fr.series(feed, lamp[1], wire=(BU, 0.75))
            fr.series(lamp[2], back, wire=(BU, 0.75))
    return d


def _by_run(d) -> frozenset[tuple[str, ...]]:
    """_cols with a run's terminal number dropped: the two forms number terminals alike by luck."""
    return frozenset(tuple(re.sub(r"(-X[12]:(?:24V|0V)):\d+", r"\1", s) for s in w) for w in _cols(d))


def test_the_growing_run_series_keeps_the_hand_wired_wires():
    assert _by_run(_growing_run(series=True)) == _by_run(_growing_run(series=False))
