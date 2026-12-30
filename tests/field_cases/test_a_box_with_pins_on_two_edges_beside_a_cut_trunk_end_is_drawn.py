"""Field case: a unit holding a box wired on both edges, with a cut supply reference at the end of the row beside it, draws on one page.
The bug: the room of that reference was asked between two columns that stand over one x, so no x solved and the unit got no page.
Fixed by designer R7538: the room is asked of the column beside (BOX-SIDES)."""

from typing import NamedTuple

import fransys as fr
from _field_designs import drawn_findings, fc_unit
from fransys.colours import BK


class Plug(NamedTuple):
    XS1: fr.Device


@fc_unit("demo")
def _drive(d: fr.Design) -> Plug:
    """Box pins 1 and 2 on the head edge, 3 and 4 on the foot edge; two sensors on one 24 V terminal."""
    x11 = d.terminal_strip("X11", "DEMO-TB-2.5")
    plus, minus, ctl, fbk, *signals = (x11.run(n, 1)[1] for n in ("24VDC", "0VDC", "CTL", "FBK", "SIG1", "SIG2"))
    fuse = d.terminal_strip("X12", "DEMO-TB-FUSE-2.5").run("F", 1)[1]
    box = d.device("M1", "DEMO-IO-CLAMPS", unused=("x1", "x2", "x4"))
    xs1 = d.device("XS1", "DEMO-PLUG-8", interface=True)
    for i, signal in enumerate(signals, start=1):
        sensor = d.device(f"S{i}", "DEMO-SENSOR-2W")
        cable = d.cable(f"W{i}", "DEMO-CBL-4G1.5")
        cable.core(1, sensor.sig[1], plus)
        cable.core(2, sensor.sig[2], signal)
    fed = ((plus, fuse.inner), (minus, box.clamps[1]), (fuse.outer, box.clamps[2]), (ctl, box.clamps[3]), (box.clamps[4], fbk))
    for start, end in fed:
        fr.series(start, end, wire=(BK, 0.5))
    trunk = d.cable("W9", "DEMO-CBL-8G0.75")
    for core, end in enumerate((plus, minus, ctl, fbk, *signals), start=1):
        trunk.core(core, xs1.x1[core], end)
    return Plug(xs1)


def test_a_box_with_pins_on_two_edges_beside_a_cut_trunk_end_is_drawn_on_one_page() -> None:
    d = fr.design("demo_parts")
    d.add(_drive, "U1")
    result = fr.build(d, fr.document("demo", "demo", pages=(fr.PageKind.SCHEMATIC,)))
    assert not [f.code for f in drawn_findings(result) if f.severity is fr.Severity.ERROR]
    assert len(result.page_svgs) == 1
