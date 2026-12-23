"""Field case: a feeder unit with a source strip, breaker and motor on a PE cable core.
The bug: the motor's PE rise aimed into the breaker's footprint, so the wire became a reference pair on its own page.
Fixed by R6522: a rise whose goal is closed ends on its own net's wire."""

from typing import NamedTuple

import fransys as fr
from _model_build_cover import unit_document
from fransys.colours import BK


class _Io(NamedTuple):
    feed: fr.TerminalStrip


def test_the_motor_earth_wire_is_drawn_not_referenced() -> None:
    @fr.unit("demo-feeder", revision=1, interface_version=1, date="2026-01-01", text="x", by="AB")
    def feeder(u: fr.Design) -> _Io:
        with u.group("M1", "Feeder 1"):
            x = u.terminal_strip("X1", "DEMO-TB-2.5", 3, pe="DEMO-TB-PE-2.5")
            m = u.device("M1", "DEMO-MOTOR-4KW")
            w = u.cable("W1", "DEMO-CBL-4G1.5", length_m=25)
            x0, f = u.terminal_strip("X0", "DEMO-TB-2.5", 3, interface=True), u.device("F1", "DEMO-MCB-3P")
            for i, (line, pin) in enumerate((("1", "U"), ("3", "V"), ("5", "W")), 1):
                fr.series(x0[i], getattr(f.element, line), wire=(BK, 2.5))
                fr.series(getattr(f.element, str(2 * i)), x[i], wire=(BK, 2.5))
                w.core(i, x[i], getattr(m.motor, pin))
            w.core(4, x.run("PE", 1)[1], m.motor.PE)
        return _Io(x0)

    d = fr.design("demo_parts")
    d.add(feeder, "U1")
    built = fr.build(d, unit_document("demo-feeder"))
    assert [f for f in fr.check(built) if f.code == "WIRE_AS_REFERENCE"] == []
