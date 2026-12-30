"""An item by others shows only the terminals in use (R6318 B1); our own shows every pin."""

import fransys as fr
import pytest
from _drawn_pages import drawn_pages
from _factory import folded
from _model_build_cover import cabinet_document, unit_document
from board_cab import Open
from fransys.colours import BK

from electrical_symbols import LIBRARY
from fransys_layout import lay_out_cables


@folded
def _built(part: str, pins: tuple[str, ...], *, external: bool) -> fr.BuildResult:
    d = fr.design("demo_parts", location="C1")
    cabinet = d.location("C1", "Cabinet")
    x1 = d.device("X1", part, external=external)
    strip = d.terminal_strip("X9", "DEMO-TB-2.5", 2)
    cable = d.cable("W1", "DEMO-CBL-4G1.5", length_m=2)
    for core, pin in enumerate(pins, start=1):
        end = x1.x1[int(pin)] if pin.isdigit() else getattr(x1.input, pin)
        cable.core(core, end, strip[core].outer)
    return fr.build(d, cabinet_document(cabinet))


def _box_markings(result: fr.BuildResult) -> set[str]:
    symbols = (s for page in drawn_pages(result.model).values() for s in page.symbols)
    return {text for s in symbols if s.key == "generic-box" for _, text in s.slots}


@pytest.mark.rule("HIDE-UNUSED-PINS-UNIT")
@pytest.mark.parametrize(("external", "cells"), [(True, 1), (False, 4)])
def test_a_connector_end_by_others_shows_only_its_cabled_pin(*, external: bool, cells: int) -> None:
    layout = lay_out_cables(_built("DEMO-CONN-4P", ("1",), external=external).model, LIBRARY)[0]
    (block,) = layout.blocks.values()
    assert sorted(len(end.cells) for end in block.ends) == sorted((1, cells))


@pytest.mark.rule("HIDE-UNUSED-PINS-UNIT")
@pytest.mark.parametrize("hide", [False, True])
def test_a_units_cable_drawing_hides_the_idle_pins_of_an_item_by_others(*, hide: bool) -> None:
    """In a unit, the end by others shows its cabled pin alone whatever the unit's profile; the unit's own end keeps all four."""

    @fr.unit("demo-lead", revision=1, interface_version=1, date="2026-01-01", text="x", by="AB")
    def lead(u: fr.Design) -> Open:
        if hide:
            u.layout.profile(hide_unused_pins=True)
        theirs, ours = u.device("X1", "DEMO-CONN-4P", external=True), u.device("X2", "DEMO-CONN-4P")
        u.cable("W1", "DEMO-CBL-4G1.5", length_m=2).core(1, theirs.x1[1], ours.x1[1])
        return Open()

    d = fr.design("demo_parts", location="C1")
    d.location("C1", "Cabinet")
    d.add(lead, "U1")
    blocks = lay_out_cables(fr.build(d, unit_document("demo-lead")).model, LIBRARY)[0].blocks.values()
    assert blocks
    assert all(sorted(len(end.cells) for end in block.ends) == [1, 4] for block in blocks)


def test_a_box_by_others_leaves_its_idle_terminals_off_the_circuit_page() -> None:
    ours, theirs = (_box_markings(_built("DEMO-PSU-24", ("L", "N"), external=by)) for by in (False, True))
    assert theirs == {"L", "N"} < ours


@pytest.mark.parametrize("part", ["DEMO-LAMP-24", "DEMO-PSU-24", "DEMO-CONN-4P"])
def test_an_item_by_others_with_no_wire_is_off_the_circuit_page_and_named(part: str) -> None:
    d = fr.design("demo_parts", location="C1")
    d.device("X1", part, external=True)
    lamp = d.device("P1", "DEMO-LAMP-24")
    fr.series(lamp.lamp[1], d.terminal_strip("X9", "DEMO-TB-2.5", 1)[1].inner, wire=(BK, 0.5))
    built = fr.build(d, cabinet_document(d.location("C1", "Cabinet")))
    assert "-X1" not in {t.text for drawing in drawn_pages(built.model).values() for t in drawing.texts}
    assert any(f.code == "FUNCTION_NOT_WIRED" and "X1" in f.message for f in built.findings)
