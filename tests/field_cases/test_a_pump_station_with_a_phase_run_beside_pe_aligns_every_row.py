"""Field case: a cabinet's L1-L3 and PE leave a bridged run each to two cable-fed pumps, a phase terminal standing beside PE terminals (KI-127).
Not a bug (R5882, R800): the build drops one alignment because no y holds both strips' head lines; the test pins that one drop."""

from typing import NamedTuple

import fransys as fr
import pytest
from _factory import salted
from _field_designs import fc_design
from _model_build_cover import unit_document
from fransys.colours import BK, BN, BU, GNYE, GY


class _Io(NamedTuple):
    LS: tuple[fr.Run, ...]
    N: fr.Run
    PE: fr.Run
    OUT: tuple[fr.Run, ...]
    PE_OUT: fr.Run


_PHASES = (("U", BN), ("V", BK), ("W", GY))


@fr.unit("demo-cab", revision=1, interface_version=1, date="2026-12-16", text="first", by="AB")
def _cab(u: fr.Design) -> _Io:
    x1 = u.terminal_strip("X1", "DEMO-TB-2.5", pe="DEMO-TB-PE-2.5", interface=True)
    feeds = tuple(x1.run(f"L{k}", 1) for k in range(1, 4))
    pe1 = x1.run("PE", 1, rail=fr.PE)
    lamp, n1 = u.device("H1", "DEMO-LAMP-24"), x1.run("N", 1)
    fr.series(feeds[0][1].inner, lamp.lamp[1], wire=(BN, 0.5))
    fr.series(lamp.lamp[2], n1[1].inner, wire=(BU, 0.5))
    x3 = u.terminal_strip("X3", "DEMO-TB-2.5", pe="DEMO-TB-PE-2.5", interface=True)
    out = tuple(x3.run(f"L{k}", 2, bridged=True) for k in range(1, 4))
    for run, feed in zip(out, feeds, strict=True):
        fr.series(feed[1].inner, run[1].inner, wire=(BK, 2.5))
    pe3 = x3.run("PE", 2, bridged=True)
    fr.series(pe1[1].inner, pe3[1].inner, wire=(GNYE, 2.5))
    fr.earth(pe1[1])
    return _Io(feeds, n1, pe1, out, pe3)


def _build() -> fr.BuildResult:
    d = fc_design("PE", location="CAB")
    cabinet = d.location("CAB", "Cabinet")
    cab = d.add(_cab, "U1", location=None)
    out, pe3 = cab.OUT, cab.PE_OUT
    x0 = d.terminal_strip("X2", "DEMO-TB-2.5", pe="DEMO-TB-PE-2.5", external=True)
    for k, run in enumerate(cab.LS, 1):
        fr.series(x0.run(f"L{k}", 1)[1].inner, run[1].outer, wire=(BK, 2.5))
    fr.series(x0.run("N", 1)[1].inner, cab.N[1].outer, wire=(BU, 0.5))
    fr.series(x0.run("PE", 1)[1].inner, cab.PE[1].outer, wire=(GNYE, 2.5))
    for n in (1, 2):
        with d.group(f"P{n}", f"Pump {n}"):
            motor = d.device(f"M{n}", "DEMO-MOTOR-4KW")
            cable = d.cable(f"W{n}", "DEMO-CBL-4G1.5")
            for (pin, colour), run in zip(_PHASES, out, strict=True):
                cable.core(colour, run[n].outer, getattr(motor.motor, pin))
            cable.core(GNYE, pe3[n].outer, motor.motor.PE)
    return fr.build(d, unit_document(cabinet), unit_document(cab))


@pytest.mark.parametrize("salt", ["-", "a", "b", "c", "d", "e"])
def test_the_pump_station_drops_exactly_the_one_alignment_no_y_can_hold(salt: str) -> None:
    """X1's and X3's head lines cannot both hold (straight joins level them, X1 L1 feeds X3 L1:1 below its trunk): one drop, X3's (R5882)."""
    with salted(salt):
        built = _build()
    drops = [f.message for f in built.findings if f.code == "ALIGN_DROPPED"]
    assert len(drops) == 1
    assert drops[0].startswith("page 2: row group U1-X3, row 0:")
