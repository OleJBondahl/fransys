"""Field case: a supply whose output has unwired pins, hidden, stands over the module it feeds.
The bug: pairing counted every port of a function, drawn or not, so a five-pin output never matched a two-pin group.
Fixed by layout-0128 (amending layout-0122), pairing counts the ports each side draws."""

import fransys as fr
import pytest
from _drawn_facts import item_box, pin_x
from _model_build_cover import unit_document
from fransys.colours import BN, BU

from fransys_model.layout import LinkMarker, layout_of
from fransys_model.vocab.tables import functions, items, terminals


def _built(mpn: str, plus: str, minus: str):
    """The built model: two supplies of `mpn` from terminals into one redundancy module."""
    d = fr.design("demo_parts", location="CAB")
    d.layout.profile(hide_unused_pins=True)
    cab = d.location("CAB", "Cabinet")
    ac = d.terminal_strip("X1", "DEMO-TB-2.5", 2)
    live, neutral = ac.run("L", 2, bridged=True), ac.run("N", 2, bridged=True)
    with d.group("G", "Supply"):
        m1 = d.device("M1", "DEMO-RED-2IN")
        psus = [d.device(f"G{n}", mpn) for n in (1, 2)]
    for n, psu in enumerate(psus, start=1):
        fr.series(live[n].outer, psu.input.L, wire=(BN, 1.5))
        fr.series(neutral[n].outer, psu.input.N, wire=(BU, 1.5))
        group = getattr(m1, f"in_{n}")
        fr.series(getattr(psu.output, plus), getattr(group, f"{n}+"), wire=(BN, 1.5))
        fr.series(getattr(psu.output, minus), getattr(group, f"{n}-"), wire=(BU, 1.5))
    rail = d.terminal_strip("X2", "DEMO-TB-2.5", 2)
    d.dc_supply("S", plus=getattr(m1.out, "+"), minus=getattr(m1.out, "-"), voltage=24)
    fr.series(getattr(m1.out, "+"), rail.run("P", 2, bridged=True, rail=fr.L_PLUS)[1].outer, wire=(BN, 1.5))
    fr.series(getattr(m1.out, "-"), rail.run("M", 2, bridged=True, rail=fr.M)[1].outer, wire=(BU, 1.5))
    doc = unit_document(cab)
    return fr.build(d, doc).model


def _check(model, plus: str, minus: str) -> None:
    """No marker to the module, the drawn output pins over the input pins, one page."""
    module = item_box(model, "M1")
    psus = {n: item_box(model, f"G{n}") for n in (1, 2)}
    boxed = {i.id for i in items(model).values() if i.key[-1].split("/")[-1] in ("M1", "G1", "G2")}
    fn_of = {pid: functions(model)[p.function] for pid, p in terminals(model).items()}
    wires = [m for m in layout_of(model, LinkMarker).values() if fn_of[m.port].item in boxed and fn_of[m.port].key[-1] != "out"]
    assert not wires, "a wire between a supply and the module is a link marker"
    for n, psu in psus.items():
        assert pin_x(psu, f"output.{plus}") == pin_x(module, f"in_{n}.{n}+")
        assert pin_x(psu, f"output.{minus}") == pin_x(module, f"in_{n}.{n}-")
    assert {module.page, *(psu.page for psu in psus.values())} == {module.page}


@pytest.mark.parametrize(("mpn", "plus", "minus"), [("DEMO-PSU-24", "+", "-"), ("DEMO-PSU-24-5OUT", "+1", "-1")])
def test_output_stands_over_the_module(mpn: str, plus: str, minus: str) -> None:
    """The control two-pin output pairs today; the five-pin one with three unwired pins hidden draws two and pairs."""
    _check(_built(mpn, plus, minus), plus, minus)
