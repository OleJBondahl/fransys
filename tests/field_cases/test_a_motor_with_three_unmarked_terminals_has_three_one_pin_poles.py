"""Field case: a three-phase motor's terminals U, V and W are three one-pin poles.
The bug: `poles_of` fell back on the removed `unlinked_poles`, pairing consecutive pins, so U and V formed one pole and W stood alone.
Fixed by NS-2b (designer 2026-10-18, Ruling 16 item 3): no line/load side means one one-pin pole per pin."""

import fransys as fr
import pytest
from fransys.colours import BU

from fransys_model.derive.pole_lists import poles_of
from fransys_model.vocab.tables import functions, port_templates, terminals


@pytest.fixture(scope="module")
def built() -> fr.Model:
    """One design: the demo motor M1 with U, V and W wired to demo connectors."""
    d = fr.design("demo_parts")
    l0 = d.location("L0", "Workshop")
    with d.group("DRV", "Drive"):
        m = d.device("M1", "DEMO-MOTOR-4KW", location=l0)
        for pin, far in (("U", "X1"), ("V", "X2"), ("W", "X3")):
            fr.series(getattr(m.motor, pin), d.device(far, "DEMO-CONN-2P", location=l0).x1[1], wire=(BU, 0.5))
    return fr.build(d).model


def test_the_poles_are_u_v_and_w_alone(built: fr.Model) -> None:
    (motor,) = [f for f in functions(built).values() if f.name == "motor"]
    own = [p.template for p in terminals(built).values() if p.function == motor.id and p.template]
    poles = [tuple(port_templates(built)[t.id].name for t in pole.ends) for pole in poles_of(built, own)]
    assert poles == [("U", "U"), ("V", "V"), ("W", "W")]
