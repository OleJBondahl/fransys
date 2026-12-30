"""Field case: a cable between two header connectors whose pins are marked P01, P02 and named 1, 2.
The bug: the cable page and the connector list printed the pin names, the other lists the markings.
Fixed by R6834 PIN-TEXT-ONE-HOME, both read `derive.port_marking` as a list end."""

import re

import fransys as fr
from fransys_render import cable_blocks

from electrical_symbols import LIBRARY
from fransys_layout import lay_out_cables
from fransys_model import derive


def test_the_cable_page_and_the_connector_list_print_each_pins_marking() -> None:
    d = fr.design("demo_parts", location="C1")
    a1, a2 = d.device("A1", "DEMO-RELAY-MOD-2"), d.device("A2", "DEMO-RELAY-MOD-2")
    cable = d.cable("W1", "DEMO-CBL-4G1.5")
    for core, pin in enumerate(("1", "2"), start=1):
        cable.core(core, getattr(a1.j1, pin), getattr(a2.j1, pin))
    model = fr.build(d).model

    (svg,) = dict(cable_blocks(model, lay_out_cables(model, LIBRARY)[0], LIBRARY, ink="black")).values()
    texts = re.findall(r">([^<]*)</text>", svg)
    assert [t for t in texts if t in {"1", "2", "P01", "P02"}] == ["P01", "P02", "P01", "P02"]
    j1 = derive.connector_rows(model, a1.id)[0]
    assert [pin.marking for pin in j1.pins] == ["P01", "P02", "P03", "P04"]
