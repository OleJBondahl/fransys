"""Field case: a lamp outside a unit is loose-wired to the unit's interface strip; no cable reaches the unit.
The bug: the system overview's field-device view drew a line to a unit box it never made, and the write raised KeyError (OVERVIEW O9)."""

from typing import NamedTuple
lazy from pathlib import Path

import fransys as fr
from fransys.colours import BK

from fransys_model.derive import overview_view_rows


class Box(NamedTuple):
    x1: fr.TerminalStrip


@fr.unit("demo-strip-box", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")
def strip_box(u: fr.Design) -> Box:
    return Box(u.terminal_strip("X1", "DEMO-TB-2.5", 2, interface=True))


def test_the_overview_draws_the_unit_its_field_devices_hang_on(tmp_path: Path) -> None:
    d = fr.design("demo_parts")
    u1 = d.add(strip_box, "U1")
    h1 = d.device("H1", "DEMO-LAMP-24")
    fr.series(u1.x1[1], h1.lamp, u1.x1[2], wire=(BK, 0.5))
    x0 = d.terminal_strip("X0", "DEMO-TB-2.5", 3)
    fr.series(x0, d.cable("W1", "DEMO-CBL-4G1.5"), d.device("M1", "DEMO-MOTOR-4KW").motor, wire=(BK, 2.5))
    result = fr.build(d)
    written = fr.write(result, tmp_path)
    assert any(p.name == "overview.html" for p in written)
    for view in overview_view_rows(result.model, None):
        assert {end for line in view.lines for end in (line.a, line.b)} <= {box.key for box in view.boxes}, view.mode
