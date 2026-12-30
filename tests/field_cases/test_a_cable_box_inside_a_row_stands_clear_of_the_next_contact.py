"""Field case: a breaker fed by one cable from another unit, a bank of contacts beside it in its row.
The bug: the cable's reference box at the breaker's trunk end stood over the next contact: a box inside a row had no x room (R7340)."""

import fransys as fr
from _field_designs import Io, drawn_findings, fc_unit
from _model_build_cover import unit_document


@fc_unit("demo-supply")
def _supply(u):
    return Io(u.terminal_strip("X9", "DEMO-TB-FUSE-2.5", 2, interface=True), u.terminal_strip("X8", "DEMO-TB-2.5", 12, interface=True))


@fc_unit("demo-cab")
def _cab(u):
    f1 = u.device("F1", "DEMO-MCB-2P", interface=("main",))
    return Io(f1, tuple(u.device(f"K{n}", "DEMO-RLY-4CO-24", interface=("co_1", "co_2", "co_3")) for n in range(1, 5)))


@fc_unit("demo-system")
def _system(u):
    (x9, x8), (f1, relays), feed = u.add(_supply, "A"), u.add(_cab, "N"), u.cable("W90", "DEMO-CBL-4G1.5", length_m=5)
    feed.core(1, x9[1], f1.main[1])
    feed.core(2, x9[2], f1.main[3])
    for n, k in enumerate(relays):
        cable = u.cable(f"W{n + 1}", "DEMO-CBL-8G0.75", length_m=5)
        for i, contact in enumerate((k.co_1[14], k.co_2[24], k.co_3[34]), 1):
            cable.core(i, contact, x8[3 * n + i])
    return Io((), ())


def test_no_reference_box_stands_over_a_contact():
    d = fr.design("demo_parts")
    d.add(_system, "S1", location=None)
    assert [f.message for f in drawn_findings(fr.build(d, unit_document("demo-system"))) if f.code == "OVERLAP"] == []
