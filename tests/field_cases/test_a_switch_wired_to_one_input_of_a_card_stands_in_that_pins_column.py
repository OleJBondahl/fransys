"""Four push-buttons from the 24 V rail, each wired to one input pin of a PLC card, its 0 V wired to the supply.
Bug: the 0 V wire made the supply and the card a box chain, so the buttons spread across the page, away from their pins (R7209)."""

import fransys as fr
from _box_stand_case import WIRE, build, quiet
from _drawn_facts import pin_x, symbol_subjects


def _fill(d: fr.Design) -> None:
    psu, plc = d.device("T1", "DEMO-PSU-24"), d.device("K1", "DEMO-PLC-DI-4P")
    plus, minus = getattr(psu.output, "+"), getattr(psu.output, "-")
    d.dc_supply("S", plus=plus, minus=minus, voltage=24, names=("24V", "0V"))
    fr.series(plus, getattr(plc.power, "24V"), wire=WIRE)
    fr.series(minus, getattr(plc.power, "0V"), wire=WIRE)
    for i in range(1, 5):
        fr.series(plus, (switch := d.device(f"S{i}", "DEMO-PB-NO")).sw.A, wire=WIRE)
        fr.series(switch.sw.B, getattr(plc, f"di_{i}")[i], wire=WIRE)


def test_each_button_stands_in_the_column_of_the_pin_it_is_wired_to() -> None:
    result = build(_fill)
    quiet(result)
    drawn = {s.tag: s for s in symbol_subjects(result.model)}
    for i in range(1, 5):
        assert drawn[f"S{i}"].x == pin_x(drawn["K1"], f"di_{i}.{i}"), i
