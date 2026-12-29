"""Field case: a nested unit with one boundary terminal under a long unit name feeds one pole of a device beside its parent's terminals.
The bug: no room was held for the name, so OUTLINE_NO_ROOM refused the parent's drawing set. Fixed by R7119 LONE-FRAME-ROOM."""

from typing import Any, NamedTuple

import fransys as fr
import pytest
from _model_build_cover import unit_document

_UNIT: dict[str, Any] = {"revision": 1, "interface_version": 1, "date": "2026-01-01", "text": "first", "by": "AB"}


class _Io(NamedTuple):
    X1: Any


@fr.unit("demo-sensor-with-a-long-unit-name", **_UNIT)
def _sensor(u: Any) -> _Io:
    run = u.terminal_strip("X1", "DEMO-TB-2.5", interface=True).run("1", 1)
    fr.series(run[1].inner, u.device("H1", "DEMO-LAMP-24").lamp[1])
    return _Io(run)


@pytest.mark.parametrize("at", [0, 1, 2])
def test_the_frame_around_the_one_terminal_is_drawn(at):
    name = f"demo-pole-panel-{at}"

    @fr.unit(name, **_UNIT)
    def panel(u: Any) -> _Io:
        lone = u.add(_sensor, "U2").X1
        with u.group("A", "Feed"):
            x2 = u.terminal_strip("X2", "DEMO-TB-2.5").run("1", 3)
            q1 = u.device("Q1", "DEMO-ISO-4P")
            own = iter((x2[1], x2[2], x2[3]))
            for pole, pin in enumerate("1357"):
                fr.series(lone[1].outer if pole == at else next(own).inner, getattr(q1.main, pin))
        return _Io(x2)

    design = fr.design("demo_parts", location="CAB")
    design.location("CAB", "Cabinet")
    design.project(title="Nested poles", number="P-1", customer="Demo Co", revision=1, author="AB")
    design.revision(1, date="2026-01-01", text="First issue", created="AB")
    design.add(panel, "U1", location=None)
    codes = {finding.code for finding in fr.check(fr.build(design, unit_document(name)))}

    assert not codes & {"OUTLINE_NO_ROOM", "DRAWN_READ_INCOMPLETE"}
