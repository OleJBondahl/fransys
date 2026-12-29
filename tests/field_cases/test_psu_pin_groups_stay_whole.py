"""Field case: a 24 V supply box with an AC input, a DC output and a contact pair 13 and 14 keeps its groups whole.
The bug: the contact's pins shared the rank of + and sorted among the output pins, so the bottom read 13, +, -.
Fixed by layout-0099 and model-0121, a pin group is a function that stays whole on a box side."""

import fransys as fr
from _drawn_facts import symbol_subjects
from _model_build_cover import unit_document
from fransys.colours import BU

from fransys_model.vocab.enums import FunctionKind
from fransys_model.vocab.tables import functions


def _t1_sides() -> tuple[dict[str, list[str]], FunctionKind, int]:
    """T1's pins by side as `function.pin`, the dc_ok kind and how many placements dc_ok has."""
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    with d.group("G", "Group"):
        psu = d.device("T1", "DEMO-PSU-24-OK")
        lamps = [d.device(f"P{i}", "DEMO-LAMP-24") for i in range(3)]
    d.ac_supply("MAINS", 230, psu.input.L, n=psu.input.N)
    d.dc_supply("CONTROL", psu.output)
    plus = [psu.dc_ok[13], *(lamp.lamp[1] for lamp in lamps)]
    minus = [*(lamp.lamp[2] for lamp in lamps), psu.dc_ok[14]]
    for rail, members in ((getattr(psu.output, "+"), plus), (getattr(psu.output, "-"), minus)):
        fr.series(rail, *members, wire=(BU, 0.5))  # a chain: no pin takes more than two conductors
    doc = unit_document(cab)
    model = fr.build(d, doc).model
    drawn = symbol_subjects(model)
    (box,) = (s for s in drawn if s.key == "generic-box" and s.tag == "T1")
    sides, offsets = dict(box.sides), dict(box.offsets)
    found: dict[str, list[str]] = {}
    for port in sorted(sides, key=lambda name: offsets[name]):
        found.setdefault(sides[port], []).append(port)
    (contact,) = (f for f in functions(model).values() if f.name == "dc_ok")
    stands = sum(s.owner == contact.id.value for s in drawn)
    return found, contact.kind, stands


def test_the_dc_output_pins_stand_before_the_dc_ok_pins_and_the_ac_input_is_on_top() -> None:
    sides, kind, stands = _t1_sides()
    assert sides["n"] == ["input.L", "input.N"]
    assert sides["s"] == ["output.+", "output.-"]
    assert kind is FunctionKind.CONTACT_MAKE
    assert stands >= 1  # the contact stands in its own circuit, apart from the box
