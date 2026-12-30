"""Field case: a box wired to a chain box through supply symbols alone is drawn (BOX-BY-ITS-PINS, R7304)."""

from itertools import pairwise

import fransys as fr
from _drawn_facts import symbol_subjects
from _model_build_cover import unit_document
from fransys.colours import BK, RD


def _build():
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    with d.group("PS", "Supply"):
        psu = d.device("T1", "DEMO-PSU-24")
    d.ac_supply("MAINS", 230, psu.input.L, n=psu.input.N)
    d.dc_supply("S", psu)
    with d.group("CH", "Chain"):
        mods = [d.device(f"D{i}", "DEMO-MODULE-2P-COM4") for i in range(1, 4)]
        sensor = d.device("B1", "DEMO-SENSOR-2W")
    fr.series(getattr(psu.output, "-"), mods[0].pwr.minus, wire=(BK, 1.0))
    fr.series(getattr(psu.output, "+"), mods[0].pwr.plus, wire=(RD, 1.0))
    for a, b in pairwise(mods):
        fr.series(a.pwr.plus, b.pwr.plus, wire=(RD, 1.0))
        fr.series(a.pwr.minus, b.pwr.minus, wire=(BK, 1.0))
        for pin in "1234":
            fr.series(getattr(a.OUT, pin), getattr(b.IN, pin), wire=(BK, 0.5))
    # B1's two wires end on D1's free IN connector; both are supply conductors
    for sign, pin, colour in (("+", "1", RD), ("-", "2", BK)):
        fr.series(getattr(psu.output, sign), getattr(mods[0].IN, pin), wire=(colour, 1.0))
        fr.series(getattr(mods[0].IN, pin), getattr(sensor.sig, pin), wire=(colour, 1.0))
    return fr.build(d, unit_document(cab))


def test_a_box_fed_only_by_supply_symbols_is_drawn() -> None:
    built = _build()
    assert "B1" in {s.tag for s in symbol_subjects(built.model)}
    assert "CONNECTION_NOT_DRAWN" not in {f.code for f in built.findings}
