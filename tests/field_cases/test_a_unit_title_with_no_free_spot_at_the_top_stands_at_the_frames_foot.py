"""Field case: two units with a long title, their connector pins wired from above to lamps the system holds.
The bug: no slide and no rise cleared the frame's title of those wires, and it stayed on them (OVERLAP). Fixed by R7544."""

from typing import NamedTuple

import fransys as fr
from _field_designs import fc_design, fc_unit, lamped_plug
from _model_build_cover import unit_document
from fransys.colours import BK

from fransys_model.layout import Page, layout_of

W = (BK, 0.5)


class _None(NamedTuple):
    pass


_valve_box = fc_unit("demo-valve-box", title="Valve box for the dosing pumps on the north side of the pump hall")(lamped_plug)


@fc_unit("demo-plant", title="Plant")
def _plant(u: fr.Design) -> _None:
    for box in (1, 2):
        pins = u.add(_valve_box, f"VB{box}", location=None).X1.x1
        for i, pin in enumerate((1, 3, 5), 1):
            lamp = u.device(f"E{box}{i}", "DEMO-LAMP-24").lamp
            fr.series(pins[pin], lamp[1], wire=W)
            fr.series(pins[pin + 1], lamp[2], wire=W)
    return _None()


def test_no_wire_runs_through_a_frames_title() -> None:
    d = fc_design("Demo plant", location="PL")
    d.add(_plant, "U1", location=None)
    built = fr.build(d, unit_document("demo-plant"))
    assert len(layout_of(built.model, Page)) == 3
    assert [f.message for f in fr.check(built) if f.code == "OVERLAP"] == []
