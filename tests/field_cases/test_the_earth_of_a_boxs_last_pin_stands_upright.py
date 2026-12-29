"""Field case: the earth of a connector box's last pin stood sideways, its lead along the box's outline, and no finding said so."""

import fransys as fr
from _model_build_cover import cabinet_document
from fransys.colours import BU
from test_names_is_the_one_naming_of_a_supply import _model as _two_supply_pins

from fransys_model.layout import Orientation, PowerSymbol, layout_of


def test_the_earth_of_a_boxs_last_pin_stands_upright_like_its_neighbour() -> None:
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    x1 = d.device("X1", "DEMO-HSG-4F")
    strip = d.terminal_strip("X10", "DEMO-TB-2.5", 2)
    for n in (1, 2):
        fr.series(strip[n].outer, x1.x1[n], wire=(BU, 0.5))
    fr.earth(x1.x1[3], x1.x1[4])
    model = fr.build(d, cabinet_document(cab)).model
    symbols = layout_of(model, PowerSymbol).values()
    assert [s.orientation for s in symbols] == [Orientation.R180, Orientation.R180]


def test_a_supply_pins_lead_crosses_no_neighbours_name() -> None:
    result = _two_supply_pins()
    assert layout_of(result.model, PowerSymbol)
    assert [f for f in fr.check(result) if str(f.code) == "OVERLAP"] == []
