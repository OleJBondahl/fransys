"""Field case: a box with supply + on top and - at the foot, and a load chain between the same two supply strips.
The bug: the chain stood upside down, 0 V on top, because each of the box's pins biased the chain end on its net.
Fixed by R6971: a supply input that meets both ends of a chain biases neither; a card output still heads its load."""

from types import SimpleNamespace
from typing import Any, cast

import fransys as fr
import pytest
from _drawn_facts import symbol_subjects
from _factory import folded
from _model_build_cover import unit_document
from fransys_el.placement_pins import _input_of

from fransys_model.vocab.tables import functions, terminals


@folded
def _built() -> Any:
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    u = d.device("U2", "DEMO-SAFETY-RLY-24")
    x4, x5 = (d.terminal_strip(n, "DEMO-TB-2.5") for n in ("X4", "X5"))
    plus, minus = x4.run("24V", bridged=True), x5.run("0V", bridged=True)
    fr.series(plus, u.power.A1)
    fr.series(minus, u.power.A2)
    first, second = (d.device(n, "DEMO-PB-NC").sw for n in ("B11", "B12"))
    coil = d.device("KC1", "DEMO-CTR-3P-24").coil
    fr.series(plus, first.A)
    fr.series(first.B, second.A)
    fr.series(second.B, coil.A1)
    fr.series(coil.A2, minus)
    return fr.build(d, unit_document(cab)).model


def test_the_chain_stands_with_its_supply_end_on_top() -> None:
    y_of = {s.tag: s.y for s in symbol_subjects(_built())}
    assert y_of["B11"] < y_of["B12"] < y_of["KC1"]


@pytest.mark.parametrize("pin", [1, 2])
def test_a_card_output_stays_above_its_load_whichever_lamp_pin_it_is_wired_to(pin: int) -> None:
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    card = d.device("U2", "DEMO-MODULE-2P-COM4")
    x1, x2 = (d.terminal_strip(n, "DEMO-TB-2.5") for n in ("X1", "X2"))
    out, common = x1.run("P", bridged=True), x2.run("M", bridged=True)
    fr.series(out, card.OUT[1])
    fr.series(common, card.IN[1])
    lamp = d.device("P1", "DEMO-LAMP-24").lamp
    fr.series(out, lamp[pin])
    fr.series(lamp[3 - pin], common)
    y_of = {s.tag: s.y for s in symbol_subjects(fr.build(d, unit_document(cab)).model)}
    assert y_of["P:1"] < y_of["P1"]


def test_only_a_function_that_takes_energy_gives_its_pins_an_input() -> None:
    model = _built()
    ports = {(functions(model)[t.function].name, t.name): port for port, t in terminals(model).items()}
    env = cast("Any", SimpleNamespace(model=model))  # _input_of reads only the model
    a1, a2, out = (_input_of(env, ports[key]) for key in (("power", "A1"), ("power", "A2"), ("safe_1", "13")))
    assert a1 == a2 is not None
    assert out is None
