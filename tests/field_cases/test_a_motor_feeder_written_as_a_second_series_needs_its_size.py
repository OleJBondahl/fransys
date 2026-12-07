"""Field case: a supply series ends on a breaker, and the motor feeder is a second series that starts on the breaker.
The feeder is a power path with no default size: the build refuses each of its wires with the fix `wire=`; the supply
series keeps its size (WM3b, designer R4591)."""

import fransys as fr
from _expected_codes import expect_codes


def _feeder(size: float | None) -> fr.BuildResult:
    d = fr.design("demo_parts")
    x0 = d.terminal_strip("X0", "DEMO-TB-2.5")
    ac = d.ac_supply("400V", "230", x0[1], x0[2], x0[3], n=x0[4])
    q0, q1 = d.device("Q2", "DEMO-MCB-3P"), d.device("Q1", "DEMO-CTR-3P-24")
    f1, m1 = d.device("F1", "DEMO-OVERLOAD-3P"), d.device("M1", "DEMO-MOTOR-4KW")
    fr.series(ac, q0.element, wire=2.5)
    fr.series(q0.element, q1.main, f1.main, m1, wire=size)
    return fr.build(d)


def test_a_feeder_series_on_a_powered_port_with_no_size_is_refused_with_the_fix_wire() -> None:
    result = _feeder(None)
    expect_codes(result, "WIRE_ROW_UNRESOLVED")
    refused = [f for f in result.findings if f.code == "WIRE_ROW_UNRESOLVED"]
    assert len(refused) == 3 * 3  # three poles, three hops
    assert all("wire=" in f.message for f in refused)


def test_the_same_feeder_with_its_size_builds_without_the_refusal() -> None:
    result = _feeder(2.5)
    assert "WIRE_ROW_UNRESOLVED" not in {f.code for f in result.findings}
