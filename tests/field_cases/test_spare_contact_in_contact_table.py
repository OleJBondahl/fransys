"""Field case: a contactor's wired NO aux contact and an unwired NC contact, on the coil's own cabinet page.
The bug: an unwired NC contact was drawn alone, and the table printed a page prefix even on the coil's own page.
Fixed by model-0136 (a same-page place prints the cell only) and layout-0112 (a contact is never drawn unwired)."""

from typing import Any

import fransys as fr
import pytest
from _drawn_pages import drawn_pages
from _factory import folded
from _model_build_cover import unit_document
from fransys.colours import BU


def _plant(d, *, mains: bool = True) -> None:
    """The contactor plant; `mains=True` adds the lamp P2 on the supply, the neighbour case leaves it out."""
    psu = d.device("T1", "DEMO-PSU-24")
    mains_lamp = d.device("P2", "DEMO-LAMP-24") if mains else None
    lamp = d.device("P1", "DEMO-LAMP-24")
    motor = d.device("M1", "DEMO-MOTOR-4KW")
    q = d.device("Q1", "DEMO-CTR-3P-NC")
    blue = (BU, 0.5)
    plus = d.terminal_strip("X1", "DEMO-TB-2.5").run("24V", 5, bridged=True)  # a pin takes two conductors: the supply fans out by a bridged run
    fr.series(getattr(psu.output, "+"), plus[1].outer, wire=blue)
    loads = iter(plus[n].inner for n in range(1, 6))
    if mains_lamp is not None:
        fr.series(psu.input.L, mains_lamp.lamp[1], wire=blue)
        fr.series(psu.input.N, mains_lamp.lamp[2], wire=blue)
    fr.series(next(loads), q.coil.A1, wire=blue)
    fr.series(getattr(psu.output, "-"), q.coil.A2, wire=blue)
    fr.series(next(loads), q.aux[13], wire=blue)
    fr.series(q.aux[14], lamp.lamp[1], wire=blue)
    fr.series(getattr(psu.output, "-"), lamp.lamp[2], wire=blue)
    for pole, pin in enumerate("UVW"):
        fr.series(next(loads), q.main[2 * pole + 1], wire=blue)
        fr.series(q.main[2 * pole + 2], getattr(motor.motor, pin), wire=blue)


@folded
def _built(*, hide: bool, mains: bool = True):
    """The built result of `_plant` in one cabinet document, built once per switch and plant setting."""
    d = fr.design("demo_parts", location="CAB")
    if hide:
        d.layout.profile(hide_unused_pins=True)
    cab = d.location("CAB", "Cabinet")
    _plant(d, mains=mains)
    doc = unit_document(cab)
    return fr.build(d, doc)


def _placed(model, pin: str) -> list[Any]:
    """Every drawn symbol that prints the pin marking `pin`."""
    return [
        s
        for drawing in drawn_pages(model).values()
        for s in drawing.symbols
        if any(slot.startswith("marking.") and text == pin for slot, text in s.slots)
    ]


@pytest.mark.parametrize("hide", [True, False])
def test_the_unwired_contact_is_on_no_page(*, hide: bool) -> None:
    """The NC auxiliary (pin 21) has no symbol; the NO auxiliary (pin 13) has one, switch on or off."""
    # UNDO: layout, draw a contact without a conductor again (the unused-contact filter removed)
    model = _built(hide=hide).model
    assert _placed(model, "21") == []
    assert _placed(model, "13")


@pytest.mark.parametrize("hide", [True, False])
def test_no_lone_cell(*, hide: bool) -> None:
    """The unwired contact is not drawn, so it is no lone cell, switch on or off."""
    # UNDO: read/unused.py:without_unused, the spare branch removed (the spare comes back as a cell)
    # UNDO: layout, draw a contact without a conductor again (the unused-contact filter removed)
    found = [f for f in _built(hide=hide).findings if f.code == "LONE_CELL"]
    assert found == []
