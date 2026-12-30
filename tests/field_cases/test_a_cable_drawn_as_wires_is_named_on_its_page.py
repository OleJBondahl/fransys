"""A cable whose cores are drawn as wires printed no name (R5671 A, R6797 3A).
Its name stands once on the page, at the device that reaches every core."""

from typing import Any, NamedTuple

import fransys as fr
import pytest
from _field_designs import fc_unit
from _model_build_cover import cabinet_document
from fransys.colours import BK


class Cab(NamedTuple):
    X1: fr.TerminalStrip


@fc_unit("demo-cab")
def motor_feed(c: fr.Design) -> Cab:
    """A strip and a motor joined by a four-core cable, both ends on one page."""
    x1 = c.terminal_strip("X1", "DEMO-TB-2.5", 4, pe="DEMO-TB-PE-2.5")
    m1 = c.device("M1", "DEMO-MOTOR-4KW")
    fr.series(x1, c.cable("W1", "DEMO-CBL-4G1.5", length_m=25), m1.motor, wire=(BK, 2.5))
    return Cab(x1)


@fc_unit("demo-cab")
def screened_pairs(c: fr.Design) -> Cab:
    """A screened cable between two strips, its stubs too short for the name."""
    x1 = c.terminal_strip("X1", "DEMO-TB-2.5", 8)
    x2 = c.terminal_strip("X2", "DEMO-TB-2.5", 8)
    w1 = c.cable("W1", "DEMO-CBL-2X2X0.75-SP", length_m=5)
    for n in range(1, 5):
        w1.core(n, x1[n], x2[n])
    return Cab(x1)


def design(unit: Any = motor_feed) -> tuple[fr.Design, fr.Draft]:
    d = fr.design("demo_parts", location="CAB")
    d.location("CAB", "Cabinet")
    d.project(title="Cable name", number="P-1", customer="Example Co", revision=1, author="XX")
    d.revision(1, date="2026-01-01", text="first", created="AB")
    d.add(unit, "U1", location=None)
    return d, cabinet_document("demo-cab")


@pytest.mark.parametrize("unit", [motor_feed, screened_pairs])
def test_the_cable_is_named_once_on_its_wires(unit: Any) -> None:
    result = fr.build(*design(unit))
    names = [t.text for drawing in result.drawings.values() for t in drawing.texts if t.text.endswith("-W1")]
    assert names == ["-W1"]
    assert "LABEL_NO_ROOM" not in {f.code for f in result.findings}
