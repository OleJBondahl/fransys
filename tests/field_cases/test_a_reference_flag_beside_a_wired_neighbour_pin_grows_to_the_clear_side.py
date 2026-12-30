"""Field case: a reference flag of three lines at a pin one pitch from a wired neighbour, under a contact or on a box.
The bug: its body grew to one fixed side, so the neighbour pin's wire ran through it. Fixed by R7458: it grows to the clear side."""

import fransys as fr
import pytest
from _model_build_cover import unit_document
from fransys.colours import BU

W = (BU, 0.75)


def _terminal(d, far):
    x, y = d.terminal_strip("X1", "DEMO-TB-2.5"), d.terminal_strip("X2", "DEMO-TB-2.5", 2)
    with d.group("A", "Relays"):
        k = d.device("K1", "DEMO-RLY-2CO-24")
        fr.series(x.run("24V", bridged=True), k.co_1[11], wire=W)
        fr.series(k.co_1[12], y[1].inner, wire=W)
        for i in range(3):
            fr.series(y[1].outer, d.device(f"E{i + 1}", "DEMO-LAMP-24", location=far).lamp[1], wire=W)
        h = d.device("P1", "DEMO-LAMP-24")
        fr.series(k.co_1[14], h.lamp[1], wire=W)
        fr.series(h.lamp[2], x.run("GND", bridged=True), wire=W)


def _box(d, far):
    with d.group("PLC", "Controller"):
        a = d.device("A1", None, terminals=["2", "1", "Q0", "Q1"], external=True)
        for i in range(2):
            k = d.device(f"K{i + 1}", "DEMO-RLY-2CO-24")
            fr.series(getattr(a, f"Q{i}"), k.coil.A1, wire=W)
            fr.series(k.coil.A2, getattr(a, "1"), wire=W)
        for i in range(3):
            fr.series(getattr(a, "2"), d.device(f"E{i + 1}", "DEMO-LAMP-24", location=far).lamp[1], wire=W)


@pytest.mark.parametrize("circuit", [_terminal, _box])
def test_no_wire_runs_over_the_reference_flag(circuit) -> None:
    d = fr.design("demo_parts", location="CAB")
    cab, far = d.location("CAB", "Cabinet"), d.location("FIELD", "Field")
    circuit(d, far)
    findings = fr.build(d, unit_document(cab), unit_document(far)).findings
    assert [f.message for f in findings if f.code == "WIRE_OVER_REFERENCE"] == []
