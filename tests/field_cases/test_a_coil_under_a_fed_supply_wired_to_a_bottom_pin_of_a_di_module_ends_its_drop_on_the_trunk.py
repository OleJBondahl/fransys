"""Field case: a relay coil hangs under the minus pin of a supply fed from two terminals; its lower pin is wired to a bottom-edge pin of a DI module.
The coil's detoured drop ran along its own trunk to the trunk's end: two wire ends on one point with no port or dot (2 DANGLING_WIRE_END).
Open: KI-1705, row RISE-ENDS-ON-TREE (R5923)."""

import fransys as fr
from _model_build_cover import cabinet_document
from fransys.colours import BU

_W = (BU, 0.75)


def _build() -> fr.BuildResult:
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    g1 = d.device("G1", "DEMO-PSU-24")
    dc = d.dc_supply("24VDC", g1)
    xf = d.terminal_strip("XF", "DEMO-TB-FUSE-2.5")
    x2 = d.terminal_strip("X2", "DEMO-TB-2.5")
    with d.group("SUP", "Supply"):
        for n in (1, 2):
            fr.series(dc.plus, xf[n].inner, wire=_W)
        x0 = d.terminal_strip("X0", "DEMO-TB-2.5", 2)
        fr.series(x0[1].inner, g1.input, x0[2].inner, wire=_W)
    with d.group("CTL", "Control"):
        k1 = d.device("K1", "DEMO-RLY-2CO-24")
        fr.series(xf[2].outer, k1.coil, dc.minus, wire=_W)
    with d.group("DI", "PLC inputs"):
        di = d.device("KE1", "DEMO-PLC-DI-16")
        fr.series(k1.coil.A1, di.di_15[15], wire=_W)
        cv = d.device("QN1", "DEMO-ACT-4P-2SW")
        fr.series(di.di_9[9], cv.sw_1, wire=_W)
        fr.series(x2[1].outer, cv.sw_1[5], wire=_W)
        fr.series(di.di_10[10], cv.sw_2, wire=_W)
        fr.series(x2[2].outer, cv.sw_2[7], wire=_W)
    return fr.build(d, cabinet_document(cab))


def test_the_coils_detoured_drop_ends_on_its_trunk_and_no_wire_end_dangles() -> None:
    dangling = [f.message for f in _build().findings if f.code == "DANGLING_WIRE_END"]
    assert dangling == []
