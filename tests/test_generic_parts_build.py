"""A cabinet built from every shipped generic part draws every connection with no ERROR (spec GENERIC-PARTS A2)."""

import importlib.util
from collections import Counter
from typing import Any
lazy from pathlib import Path
lazy from types import ModuleType

import fransys as fr
from _model_build_cover import CABINET_PAGES
from fransys.parts_module import parts_module

from fransys_model.kernel import Severity
from fransys_model.vocab.tables import items, parts


def _typed(folder: Path) -> ModuleType:
    """The generated typed module, written to a file and imported, as a consumer does."""
    path = folder / "generic_typed.py"
    path.write_text(parts_module("fransys_generic"), encoding="utf-8")
    spec = importlib.util.spec_from_file_location("generic_typed", path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _cabinet(g: ModuleType, cover: Path) -> fr.BuildResult:
    d = fr.design(g, location="CAB")
    cab = d.location("CAB", "Cabinet")
    f1, f7, f2 = d.device("F1", g.mcb_3pn), d.device("F7", g.rcd_4p), d.device("F2", g.mcb_3p)
    q1, q2, b1 = d.device("Q1", g.contactor_3p), d.device("Q2", g.contactor_3p_1no), d.device("B1", g.overload_relay)
    x1, xpe = d.terminal_strip("X1", g.terminal_feedthrough, 3), d.terminal_strip("XPE", g.terminal_pe, 2)
    m1 = d.device("M1", g.motor_3ph)
    fr.series(f1.element, f7.element, wire=1.5)
    for pole in ("1", "3", "5"):
        fr.series(f7.element[int(pole) + 1], getattr(f2.element, pole), wire=1.5)
    fr.series(f2.element, q1.main, b1.main, wire=1.5)
    fr.series(f2.element, q2.main, wire=1.5)
    for n, pole in enumerate(("2", "4", "6"), start=1):
        fr.series(getattr(b1.main, pole), x1[n], wire=1.5)
    f6, f3, f4, f5 = d.device("F6", g.rcd_2p), d.device("F3", g.mcb_2p), d.device("F4", g.mcb_1p), d.device("F5", g.fuse_holder)
    d.device(None, g.fuse_link, name="link", parent=f5)
    k1, k2 = d.device("K1", g.relay_1co), d.device("K2", g.relay_2co)
    s0, s1, s2 = d.device("S0", g.emergency_stop), d.device("S1", g.push_button_nc), d.device("S2", g.push_button_no)
    s3, h1 = d.device("S3", g.selector_switch), d.device("H1", g.pilot_lamp)
    control = (
        (f6.element[2], f3.element[1]),
        (f6.element.N2, f3.element[3]),
        (f3.element[2], f4.element[1]),
        (f4.element[2], f5.element[1]),
        (f5.element[2], s0.ch_1[11]),
        (f5.element[2], s3.sw[13]),
        (s0.ch_1[12], s1.sw[11]),
        (s0.ch_1[12], k1.co_1[11]),
        (s1.sw[12], s2.sw[13]),
        (s2.sw[14], k1.coil.A1),
        (k1.co_1[14], b1.aux[95]),
        (b1.aux[96], q1.coil.A1),
        (q1.coil.A1, h1.lamp.X1),
        (s3.sw[14], k2.coil.A1),
        (s3.sw[14], k2.co_1[11]),
        (k2.co_1[14], q2.aux[13]),
        (q2.aux[14], q2.coil.A1),
        (f3.element[4], h1.lamp.X2),
        (h1.lamp.X2, q1.coil.A2),
        (q1.coil.A2, q2.coil.A2),
        (q2.coil.A2, k1.coil.A2),
        (k1.coil.A2, k2.coil.A2),
    )
    for a, b in control:
        fr.series(a, b, wire=1.0)
    _field(d, g, (f4.element[2], k2.coil.A2), (x1, xpe, m1))
    return fr.build(d, fr.document("cab", cab, pages=CABINET_PAGES, cover=cover))


def _field(d: fr.Design, g: ModuleType, feed: tuple[Any, Any], motor: tuple[Any, Any, Any]) -> None:
    """The field side: a cabled 24 V supply to a sensor, a transmitter and a lamp, PLC modules, connectors and every cable."""
    x1, xpe, m1 = motor
    g1 = d.device("G1", g.psu_24v)
    xp = d.terminal_strip("X24", g.terminal_feedthrough, 3, bridged=True)
    xm = d.terminal_strip("X0V", g.terminal_feedthrough, 4, bridged=True)
    a1, a2, a3 = d.device("A1", g.plc_di_8ch), d.device("A2", g.plc_do_8ch), d.device("A3", g.plc_ai_8ch)
    x2, x3, x4 = d.device("X2", g.connector_2p), d.device("X3", g.connector_4p), d.device("X4", g.connector_8p)
    b2, b3, h2 = d.device("B2", g.sensor_pnp_3w), d.device("B3", g.transmitter_2w), d.device("H2", g.pilot_lamp)
    fr.series(getattr(g1.output, "+"), xp[1], wire=1.0)
    fr.series(getattr(g1.output, "-"), xm[1], wire=1.0)
    fr.series(a3.ai_1[2], xm[4], wire=0.5)
    for a, b in (
        (x3.x1[1], b2.power[1]),
        (x3.x1[3], b2.power[3]),
        (x3.x1[4], b2.out[4]),
        (x2.x1[1], getattr(b3.loop, "+")),
        (x2.x1[2], getattr(b3.loop, "-")),
    ):
        fr.series(a, b, wire=0.5)
    for a, b in ((x4.x1[1], h2.lamp.X1), (x4.x1[2], h2.lamp.X2)):
        fr.series(a, b, wire=1.0)
    cores = {
        ("W1", g.cable_4g2_5): ((x1[1], m1.motor.U), (x1[2], m1.motor.V), (x1[3], m1.motor.W), (xpe[1], m1.motor.PE)),
        ("W2", g.cable_3g1_5): ((feed[0], g1.input.L), (feed[1], g1.input.N), (xpe[2], g1.input.PE)),
        ("W3", g.cable_2x2x0_5): ((xp[2], x3.x1[1]), (a1.di_1[1], x3.x1[4]), (xm[3], x3.x1[3])),
        ("W4", g.cable_2x2x0_5_screened): ((xp[3], x2.x1[1]), (a3.ai_1[1], x2.x1[2])),
        ("W5", g.cable_5x2_5): ((a2.do_1[1], x4.x1[1]), (xm[2], x4.x1[2])),
    }
    for (tag, part), pairs in cores.items():
        cable = d.cable(tag, part)
        for core, (a, b) in enumerate(pairs, start=1):
            cable.core(core, a, b)
        cable.spare()


def test_every_generic_part_builds_into_one_cabinet_with_every_connection_drawn(tmp_path: Path) -> None:
    (tmp_path / "c.md").write_text("# c\n", encoding="utf-8")
    result = _cabinet(_typed(tmp_path), tmp_path / "c.md")
    library = {p.id for p in parts(result.model).values() if p.key[1] == "fransys-generic"}
    assert {i.part for i in items(result.model).values()} - {None} == library
    assert [f.code for f in result.findings if f.severity is Severity.ERROR] == []
    assert Counter(f.code for f in result.findings)["CONNECTION_NOT_DRAWN"] == 0
