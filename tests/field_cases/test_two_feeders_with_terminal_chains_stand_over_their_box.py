"""Field case: two supplies fed from terminal runs stand over the module they feed, not beside it.
The bug: a supply fed from terminals shared its column, so both stood beside the module and all four wires were link markers.
Fixed by layout-0122 (amending layout-0107 How 3): a feeder at the bottom of its column attaches with its column."""

from typing import Any

import fransys as fr
from _drawn_facts import pin_x, symbol_subjects
from _model_build_cover import unit_document
from fransys.colours import BN, BU

from fransys_model.layout import LinkMarker, layout_of
from fransys_model.vocab.tables import functions, items, terminals


def _built() -> Any:
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    ac = d.terminal_strip("X1", "DEMO-TB-2.5", 2)
    live, neutral = ac.run("L", 2, bridged=True), ac.run("N", 2, bridged=True)
    with d.group("G", "Supply"):
        m1 = d.device("M1", "DEMO-RED-2IN")
        psus = [d.device(f"G{n}", "DEMO-PSU-24") for n in (1, 2)]
    for n, psu in enumerate(psus, start=1):
        fr.series(live[n].outer, psu.input.L, wire=(BN, 1.5))
        fr.series(neutral[n].outer, psu.input.N, wire=(BU, 1.5))
        group = getattr(m1, f"in_{n}")
        fr.series(getattr(psu.output, "+"), getattr(group, f"{n}+"), wire=(BN, 1.5))
        fr.series(getattr(psu.output, "-"), getattr(group, f"{n}-"), wire=(BU, 1.5))
    rail = d.terminal_strip("X2", "DEMO-TB-2.5", 2)
    d.dc_supply("S", plus=getattr(m1.out, "+"), minus=getattr(m1.out, "-"), voltage=24)
    fr.series(getattr(m1.out, "+"), rail.run("P", 2, bridged=True, rail=fr.L_PLUS)[1].outer, wire=(BN, 1.5))
    fr.series(getattr(m1.out, "-"), rail.run("M", 2, bridged=True, rail=fr.M)[1].outer, wire=(BU, 1.5))
    doc = unit_document(cab)
    return fr.build(d, doc).model


def _box(model, tag: str) -> tuple[object, Any]:
    """The (page, generic box) drawn for the function of item `tag`."""
    (found,) = ((one.page, one) for one in symbol_subjects(model) if one.key == "generic-box" and one.tag == tag)
    return found


def _held_by(model, held: set[Any]) -> list[tuple[object, Any]]:
    """The (page, drawn symbol) pairs drawn for the functions in `held`."""
    return [(one.page, one) for one in symbol_subjects(model) if one.owner in held]


def test_supplies_fed_from_terminals_stand_over_the_module_pin_over_pin() -> None:
    """No marker to the module, output pins over input pins, strip terminals on the same page."""
    model = _built()
    module_page, module = _box(model, "M1")
    psus = {n: _box(model, f"G{n}") for n in (1, 2)}
    boxes = [module, *(box for _, box in psus.values())]
    box_items = {f.item for f in functions(model).values() if f.id.value in {b.owner for b in boxes}}
    fn_of = {pid: functions(model)[p.function] for pid, p in terminals(model).items()}
    wires = [m for m in layout_of(model, LinkMarker).values() if fn_of[m.port].item in box_items and fn_of[m.port].key[-1] != "out"]
    assert not wires, "a wire between a supply and the module is a link marker"
    for n, (_, psu) in psus.items():
        for out in ("+", "-"):
            assert pin_x(psu, f"output.{out}") == pin_x(module, f"in_{n}.{n}{out}")
    strip = {i for i, one in items(model).items() if one.key[0] == "X1" and len(one.key) == 4}
    held = {f.id.value for f in functions(model).values() if f.item in strip}
    held_pins = _held_by(model, held)
    assert len(held_pins) == 4
    assert {p for p, _ in (*held_pins, (module_page, module), *psus.values())} == {module_page}
