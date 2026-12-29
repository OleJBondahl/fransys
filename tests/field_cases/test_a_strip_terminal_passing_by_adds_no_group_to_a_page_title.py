"""A page of one group's devices passes through a strip terminal of a second group, whose devices stand on another page.
The bug: the title named the second group too, though the page draws no device of it (fixed by R6652)."""

import fransys as fr
import pytest
from _model_build_cover import cabinet_document, unit_document
from fransys.colours import BU
from test_a_terminal_copy_adds_no_group_to_a_page_title import _cab

from fransys_model.derive import page_title
from fransys_model.layout import Page, layout_of

_W = (BU, 0.5)


def _titles(*, heater_has_a_device: bool, heater_has_a_copy: bool = False) -> list[str]:
    d = fr.design("demo_parts", location="FIELD")
    field = d.location("FIELD", "Field")
    with d.group("AAA", "Pump"):
        p1 = d.device("P1", "DEMO-LAMP-24")
        p2 = d.device("P2", "DEMO-LAMP-24")
    with d.group("BBB", "Heater") as heater:
        t = d.terminal_strip("X2", "DEMO-TB-2.5", 1)[1]
        if heater_has_a_device:
            p9 = d.device("P9", "DEMO-LAMP-24")
            p8 = d.device("P8", "DEMO-LAMP-24")
            fr.series(p9.lamp[2], p8.lamp[1], wire=_W)
            fr.layout.sheet(heater)
        if heater_has_a_copy:  # a device homed at another place, drawn here as a copy (R7128)
            copy = d.device("F1", "DEMO-OVERLOAD-A2", location=d.location("B", "Bee"))
            fr.series(d.add(_cab, "N", location=None).X1[1].outer, copy.a2.A2, t.inner, wire=_W)
    fr.series(p1.lamp[2], t.inner, wire=_W)
    fr.series(t.outer, p2.lamp[1], wire=_W)
    model = fr.build(d, unit_document("demo-cab") if heater_has_a_copy else cabinet_document(field)).model
    return [page_title(model, page) for page in sorted(layout_of(model, Page).values(), key=lambda page: page.number)]


@pytest.mark.rule("PAGE-TITLE")
@pytest.mark.parametrize(("heater_has_a_device", "expected"), [(True, ["Pump", "Heater"]), (False, ["Pump, Heater"])])
def test_a_strip_terminal_names_its_group_only_where_the_group_draws_no_device(*, heater_has_a_device: bool, expected: list[str]) -> None:
    assert _titles(heater_has_a_device=heater_has_a_device) == expected


@pytest.mark.rule("PAGE-TITLE")
def test_a_copy_from_another_set_does_not_take_the_strips_group_off_the_title() -> None:
    assert "Pump, Heater" in _titles(heater_has_a_device=False, heater_has_a_copy=True)
