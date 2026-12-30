"""Field case: close terminals whose references print two or three lines, boxes wider than the terminal pitch, stand at two and three levels.

A supply strip's bridged feed terminals each run a parallel conductor to one terminal of the outgoing strip, which feeds two motors."""

from typing import NamedTuple

import fransys as fr
import pytest
from _field_designs import fc_design
from _model_build_cover import unit_document
from fransys.colours import BK, BN, GNYE, GY


class _Io(NamedTuple):
    IN: tuple[fr.Run, ...]
    OUT: tuple[fr.Run, ...]


def _build(feeds: int) -> fr.BuildResult:
    @fr.unit("demo-cab", revision=1, interface_version=1, date="2026-12-28", text="first", by="AB")
    def _cab(u: fr.Design) -> _Io:
        x1, x3 = (u.terminal_strip(name, "DEMO-TB-2.5", pe="DEMO-TB-PE-2.5", interface=True) for name in ("X1", "X3"))
        fed = tuple(x1.run(f"L{k}", feeds, bridged=True) for k in range(1, 4))
        out = tuple(x3.run(f"L{k}", 2, bridged=True) for k in range(1, 4))
        for a, b in zip(fed, out, strict=True):
            for n in range(1, feeds + 1):
                fr.series(a[n].inner, b[1].inner, wire=(BK, 2.5))
        pe1, pe3 = x1.run("PE", 1, rail=fr.PE), x3.run("PE", 2, bridged=True)
        fr.series(pe1[1].inner, pe3[1].inner, wire=(GNYE, 2.5))
        fr.earth(pe1[1])
        return _Io((*fed, pe1), (*out, pe3))

    d = fc_design("PE", location="CAB")
    cabinet = d.location("CAB", "Cabinet")
    cab = d.add(_cab, "U1", location=None)
    x0 = d.terminal_strip("X2", "DEMO-TB-2.5", pe="DEMO-TB-PE-2.5", external=True)
    for name, run in zip(("L1", "L2", "L3", "PE"), cab.IN, strict=True):
        fr.series(x0.run(name, 1)[1].inner, run[1].outer, wire=(GNYE if name == "PE" else BK, 2.5))
    for n in (1, 2):
        motor, cable = d.device(f"M{n}", "DEMO-MOTOR-4KW"), d.cable(f"W{n}", "DEMO-CBL-4G1.5")
        for pin, colour, run in zip(("U", "V", "W", "PE"), (BN, BK, GY, GNYE), cab.OUT, strict=True):
            cable.core(colour, run[n].outer, getattr(motor.motor, pin))
    return fr.build(d, unit_document(cabinet), unit_document(cab))


@pytest.mark.parametrize("feeds", [2, 3])
def test_no_reference_hides_a_text_or_stands_on_a_neighbours_lead(feeds: int) -> None:
    """The levels hold: no box lies on its neighbour's, and no neighbour's lead runs through one."""
    codes = {f.code for f in fr.check(_build(feeds))}
    assert codes & {"TEXT_HIDES_TEXT", "WIRE_OVER_REFERENCE", "CONNECTION_NOT_DRAWN"} == set()
