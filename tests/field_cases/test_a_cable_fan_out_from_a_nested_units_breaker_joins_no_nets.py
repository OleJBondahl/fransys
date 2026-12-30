"""Field case: a nested unit's breaker fans out to three eight-core cables whose cores share two nets on one page.
The bug (v0.19.1): the build gave a DRAWING_SHORTS_NODES finding, 0 in v0.18.7 on the same model.
Open: no deciding record is named; the test is a plain regression check."""
# The real shape (R4908, R4913): one eight-core cable per valve from the cabinet, its power cores from the breaker poles.

from typing import Any, NamedTuple

import fransys as fr
from _factory import folded
from _field_designs import assert_every_connection_drawn
from _model_build_cover import unit_document
from fransys.colours import BK, GNYE

WIRE = (BK, 0.75)


class _Open(NamedTuple):
    pass


class _Io(NamedTuple):
    F1: fr.Device
    K1: fr.Device
    K2: fr.Device
    A1: fr.Device
    X1: fr.TerminalStrip


@fr.unit("demo-cab", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _cab(u: Any) -> _Io:
    f1 = u.device("F1", "DEMO-MCB-2P", interface=("main",))
    k1 = u.device("K1", "DEMO-RLY-4CO-24", interface=("co_1", "co_2", "co_3"))
    k2 = u.device("K2", "DEMO-RLY-4CO-24", interface=("co_1", "co_2", "co_3"))
    a1 = u.device("A1", "DEMO-PLC-DI-16", interface=tuple(f"di_{n}" for n in range(1, 7)))
    x1 = u.terminal_strip("X1", "DEMO-TB-FUSE-2.5-TWIN", 3, interface=(1, 2, 3))
    return _Io(f1, k1, k2, a1, x1)


@fr.unit("demo-skid", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _skid(u: Any) -> _Open:
    cab = u.add(_cab, "N")
    x9 = u.terminal_strip("X9", "DEMO-TB-FUSE-2.5", 2)
    pe = u.terminal_strip("X8", "DEMO-TB-2.5", pe="DEMO-TB-PE-2.5").run("PE", 2)
    fr.earth(pe[1])
    w0 = u.cable("W90", "DEMO-CBL-4G1.5", length_m=5)
    w0.core(1, x9[1], cab.F1.main[1])
    w0.core(2, x9[2], cab.F1.main[3])
    w0.core(GNYE, pe[1], pe[2])
    for i in (1, 2, 3):
        with u.group(f"V{i}", f"Valve {i}"):
            v = u.device(f"V{i}", "DEMO-ACT-4P-2SW")
            c = u.cable(f"W{i}", "DEMO-CBL-8G0.75", length_m=5)
            c.core(1, cab.F1.main[2], v.power[1])
            c.core(2, cab.F1.main[4], v.power[2])
            c.core(3, getattr(getattr(cab.K1, f"co_{i}"), f"{i}4"), v.drive[3])
            c.core(4, getattr(getattr(cab.K2, f"co_{i}"), f"{i}4"), v.drive[4])
            c.core(6, cab.X1[i].outer, v.sw_1[6])
            c.core(8, cab.X1[i].outer, v.sw_2[8])
            v.sw_1.plc(fr.DI, f"Pos {i}.1")
            v.sw_2.plc(fr.DI, f"Pos {i}.2")
            fr.series(v.sw_1, c, getattr(cab.A1, f"di_{2 * i - 1}"), wire=WIRE)
            fr.series(v.sw_2, c, getattr(cab.A1, f"di_{2 * i}"), wire=WIRE)
    return _Open()


@folded
def _built() -> fr.BuildResult:
    d = fr.design("demo_parts")
    d.add(_skid, "S1", location=None)
    return fr.build(d, unit_document("demo-skid"))


def _findings() -> list[fr.Finding]:
    return list(fr.check(_built()))


def test_the_fan_out_draws_every_connection_and_no_shorted_nets() -> None:
    assert [f for f in _findings() if f.code in {"DRAWING_SHORTS_NODES", "CONNECTION_NOT_DRAWN", "DANGLING_WIRE_END", "TEXT_HIDES_TEXT"}] == []


def test_the_fan_out_draws_its_nets_as_wires_that_cross_no_reference() -> None:
    assert [f.message for f in _findings() if f.code in {"WIRE_AS_REFERENCE", "WIRE_OVER_REFERENCE"}] == []  # R7350 add.3


def test_the_fan_out_build_has_no_error() -> None:
    assert [f.code for f in _findings() if f.severity is fr.Severity.ERROR] == []


def test_the_drawn_readback_sees_every_connection_of_the_fan_out() -> None:
    assert_every_connection_drawn(_built())  # KI-1636: the read-back took the record port for each stub pair's


# TEXT_HIDES_TEXT: a falling stock of this file's builds, KI-1133 (R2647, TEXT-WIRE P0).
