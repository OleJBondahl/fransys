"""A motor and a coil take energy from their supply as a lamp does (spec API-CLARITY C6.7, A9).

`actuator` and `coil` take energy by default. A part may still state `energy`.
"""

import fransys_parts
from fransys_author.design import Design
from ratings_fixtures import freeze_design, line_motor

from fransys_model.derive.facts.energy_flow import takes_energy


def test_a_motor_on_the_mains_takes_energy() -> None:
    model, p = line_motor()
    motor = p["m1"].fn("motor").id
    assert takes_energy(model, motor)


def test_a_relay_coil_on_a_24_volt_supply_takes_energy() -> None:
    d = Design(fransys_parts.load("demo_parts"))
    d.supply("24V", current="dc", rails={"P24": ("24", None), "M": ("0", None)})
    coil = d.item("DEMO-RLY-2CO-24", name="k1").fn("coil")
    d.node("P24", coil["A1"], cls="power", potential="P24")
    d.node("M", coil["A2"], cls="power", potential="M")
    model = freeze_design(d)
    assert takes_energy(model, coil.id)
