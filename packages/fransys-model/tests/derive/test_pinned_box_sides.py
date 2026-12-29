"""Decision model-0344: the sides a box's power decides (supply N, ground S, a wired supply all N).

Built from `examples/demo-parts` only.
"""

from dataclasses import replace

import fransys as fr
import pytest
from _factory import built
from fransys.colours import BU

from fransys_model.derive import pinned_box_sides
from fransys_model.elecdef import Side
from fransys_model.vocab.tables import function_templates, functions, items, port_templates, terminals


def _model() -> fr.Model:
    """Box A1 has only power pins (P on 24 V, M on 0 V); A2 has those and a loose pin S."""
    d = fr.design("demo_parts")
    with d.group("G", "Group"):
        live = d.terminal_strip("X1", "DEMO-TB-2.5", 2).run("L", 2, bridged=True, rail=fr.L_PLUS)
        zero = d.terminal_strip("X2", "DEMO-TB-2.5", 2).run("L", 2, bridged=True, rail=fr.M)
        d.dc_supply("S", plus=live[1], minus=zero[1], voltage=24)
        only = d.device("A1", None, terminals=("P", "M"), external=True)
        mixed = d.device("A2", None, terminals=("P", "M", "S"), external=True)
        fr.series(live[1].outer, only.P, wire=(BU, 0.5))
        fr.series(zero[1].outer, only.M, wire=(BU, 0.5))
        fr.series(live[2].outer, mixed.P, wire=(BU, 0.5))
        fr.series(zero[2].outer, mixed.M, wire=(BU, 0.5))
    return built(d).model


def _supply_model() -> fr.Model:
    """A 24 V PSU whose + and - are each one wire to a lamp: two-port nets, not rails."""
    d = fr.design("demo_parts")
    with d.group("G", "Group"):
        psu = d.device("T1", "DEMO-PSU-24")
        d.dc_supply("S", psu)
        lamp = d.device("H1", "DEMO-LAMP-24")
        fr.series(getattr(psu.output, "+"), lamp.lamp[1], wire=(BU, 0.5))
        fr.series(getattr(psu.output, "-"), lamp.lamp[2], wire=(BU, 0.5))
    return built(d).model


def _heater_model() -> fr.Model:
    """The SO7 probe: a heater whose only pins are + and -, wired to a PSU."""
    d = fr.design("demo_parts")
    with d.group("G", "Group"):
        psu = d.device("T1", "DEMO-PSU-24")
        d.dc_supply("S", psu)
        heater = d.device("H1", "DEMO-HEATER-24")
        fr.series(getattr(psu.output, "+"), getattr(heater.load, "+"), wire=(BU, 0.5))
        fr.series(getattr(psu.output, "-"), getattr(heater.load, "-"), wire=(BU, 0.5))
    return built(d).model


def _signal_model() -> fr.Model:
    """A3 has two loose pins on no power net."""
    d = fr.design("demo_parts")
    with d.group("G", "Group"):
        d.device("A3", None, terminals=("X", "Y"), external=True)
    return built(d).model


def _sides(model: fr.Model, tag: str) -> dict[str, str | None]:
    """The pinned side of each port of the item `tag`, by port name."""
    (item,) = (i for i in items(model).values() if i.tag is not None and i.tag.text == tag)
    own = [p for p in terminals(model).values() if functions(model)[p.function].item == item.id]
    found = pinned_box_sides(model, [p.id for p in own])
    return {p.name: found[p.id] for p in own}


@pytest.mark.rule("REFERENCE-PAIR")
def test_a_box_of_power_pins_only_has_every_pin_on_n() -> None:
    """Class: all-power boxes stand every pin on N; mixed and signal-only keep theirs."""
    model = _model()
    assert _sides(model, "A1") == {"P": "n", "M": "n"}
    assert _sides(model, "A2") == {"P": "n", "M": "s", "S": None}
    assert _sides(_heater_model(), "H1") == {"+": "n", "-": "n"}
    assert set(_sides(_signal_model(), "A3").values()) == {None}


def test_a_supply_with_each_pin_on_a_wire_has_both_on_n() -> None:
    model = _supply_model()
    (output,) = (f for f in functions(model).values() if f.name == "output")
    found = pinned_box_sides(model, [p.id for p in terminals(model).values() if p.function == output.id])
    assert set(found.values()) == {"n"}
    assert len(found) == 2


def test_a_box_with_a_signal_pin_keeps_supply_n_and_ground_s() -> None:
    assert _sides(_model(), "A2") == {"P": "n", "M": "s", "S": None}


def _resistor_model() -> fr.Model:
    """R1 has one function, 1 line and 2 load, and takes no energy: a pass-through box."""
    d = fr.design("demo_parts")
    with d.group("G", "Group"):
        r1, r2 = d.device("R1", "DEMO-RES-10K"), d.device("R2", "DEMO-RES-10K")
        fr.series(r1.resistor[2], r2.resistor[1], wire=(BU, 0.5))
    return built(d).model


@pytest.mark.rule("BOX-SIDES")
def test_a_pass_through_box_stands_line_n_and_load_s() -> None:
    """Class: every function states a line and a load and none takes energy."""
    model = _resistor_model()
    assert _sides(model, "R1") == {"1": "n", "2": "s"}


@pytest.mark.rule("BOX-SIDES")
def test_a_function_that_takes_energy_keeps_the_power_rule_though_it_states_a_pair() -> None:
    """The PSU's input takes energy: a line and a load stated on its pins pin none of them, the power rule stays."""
    model = _supply_model()
    (item,) = (i for i in items(model).values() if i.tag is not None and i.tag.text == "T1")
    (inlet,) = (f for f in functions(model).values() if f.item == item.id and f.name == "input")
    pins = port_templates(model)
    own = [p.template for p in terminals(model).values() if p.function == inlet.id and p.template is not None]
    sided = {t: replace(pins[t], side=side) for t, side in zip(own, (Side.A, Side.B), strict=True)}
    stated = replace(model, tables=model.tables | {"port_template": pins | sided})
    assert _sides(stated, "T1") == _sides(model, "T1")


@pytest.mark.rule("BOX-SIDES")
def test_a_pass_through_function_flows_whatever_else_its_box_holds() -> None:
    """Per function: the output function states a pair and takes no energy, so + stands N and - S beside the input's power rule."""
    model = _supply_model()
    (item,) = (i for i in items(model).values() if i.tag is not None and i.tag.text == "T1")
    (outlet,) = (f for f in functions(model).values() if f.item == item.id and f.name == "output")
    pins = port_templates(model)
    own = {p.name: p.template for p in terminals(model).values() if p.function == outlet.id and p.template is not None}
    sided = {own[name]: replace(pins[own[name]], side=side) for name, side in (("+", Side.A), ("-", Side.B))}
    stated = replace(model, tables=model.tables | {"port_template": pins | sided})
    assert {k: v for k, v in _sides(stated, "T1").items() if k in ("+", "-")} == {"+": "n", "-": "s"}


@pytest.mark.rule("BOX-SIDES")
def test_a_box_stating_one_side_only_is_not_pass_through() -> None:
    """Both pins of the one function state line: the box states no load, so nothing is pinned."""
    model = _resistor_model()
    (tid,) = {p.template for p in terminals(model).values() if p.name == "2" and p.template is not None}
    pins = port_templates(model)
    alone = replace(model, tables=model.tables | {"port_template": pins | {tid: replace(pins[tid], side=Side.A)}})
    assert _sides(alone, "R1") == {"1": None, "2": None}


@pytest.mark.rule("BOX-SIDES")
def test_a_part_box_side_pins_every_pin_of_its_function_over_the_power_rule() -> None:
    """DEMO-PSU-24 states no `box_side`: its pins keep the power rule; the same part with one stated has all pins there."""
    model = _supply_model()
    (output,) = (f for f in functions(model).values() if f.name == "output")
    tmpl = function_templates(model)
    assert output.template is not None
    assert output.template in tmpl
    own = [p.id for p in terminals(model).values() if p.function == output.id]
    assert set(pinned_box_sides(model, own).values()) == {"n"}
    for word, side in (("top", "n"), ("bottom", "s")):
        stated = replace(model, tables=model.tables | {"function_template": tmpl | {output.template: replace(tmpl[output.template], box_side=word)}})
        found = pinned_box_sides(stated, own)
        assert set(found.values()) == {side}


def _connector_model() -> fr.Model:
    """J1 is a 4-pin connector alone; M1 has a connector beside a relay and a supply."""
    d = fr.design("demo_parts")
    with d.group("G", "Group"):
        d.device("J1", "DEMO-CONN-4P")
        d.device("M1", "DEMO-RELAY-MOD-2")
    return built(d).model


@pytest.mark.rule("BOX-SIDES")
def test_a_box_of_connectors_only_has_every_pin_on_n() -> None:
    """CBA6: every function a connector puts every pin on N; a connector beside another function does not."""
    model = _connector_model()
    assert _sides(model, "J1") == {"1": "n", "2": "n", "3": "n", "4": "n"}
    assert _sides(model, "M1")["1"] != "n"
