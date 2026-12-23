"""Field case: a supply rail with a long name beside a box pin lost a reference's wire, and the set was refused (CONNECTION_NOT_DRAWN).
The layout kept a second solve that cleared a missed anchor outline at the price of a drawn lead (R6524, KI-1719)."""

import fransys as fr
import pytest
from _model_build_cover import cabinet_document

_LOST = {"CONNECTION_NOT_DRAWN", "REFERENCE_NOT_READABLE", "TEXT_HIDES_TEXT"}


@pytest.mark.parametrize("rail", ["LONGSUPPLYNAME", "LONGSUPPLYNAMEABCDEF"], ids=["14 letters", "20 letters"])
def test_every_reference_of_a_long_named_rail_has_its_wire(rail: str) -> None:
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    psu, plc = d.device("T1", "DEMO-PSU-24"), d.device("K1", "DEMO-PLC-DI-4P")
    plus, minus = getattr(psu.output, "+"), getattr(psu.output, "-")
    d.dc_supply("S", plus=plus, minus=minus, voltage=24, names=(rail, "0V"))
    fr.series(plus, getattr(plc.power, "24V"), wire=("BU", 0.5))
    fr.series(minus, getattr(plc.power, "0V"), wire=("BU", 0.5))
    fr.series(plus, (switch := d.device("S1", "DEMO-PB-NO"))["A"], wire=("BU", 0.5))
    fr.series(switch["B"], plc.di_1[1], wire=("BU", 0.5))
    result = fr.build(d, cabinet_document(cab))
    assert not {f.code for f in result.findings} & _LOST
