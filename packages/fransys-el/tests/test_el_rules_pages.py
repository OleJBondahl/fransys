"""Characterisation of the page role, the finished drawings and the shown mark of a conductor end."""

from dataclasses import replace
from types import SimpleNamespace
from typing import Any

import pytest
from conventions_fixtures import house
from fransys_el.draw_layout import finish_drawings
from fransys_el.write_membership import _context, _pins
from fransys_el.write_pages import write_pages
from test_write_membership import Written

from electrical_symbols import LIBRARY
from fransys_layout.core import PinRef
from fransys_model.layout import LinkMarker, PageRole, Shown, layout_of

w = Written()


@pytest.mark.rule("G09-PAGE")
@pytest.mark.parametrize(
    "groups",
    [pytest.param((), marks=pytest.mark.rule("PAGE-ROLE-FALLBACK"), id="PAGE-ROLE-FALLBACK")],
)
def test_a_plan_with_no_groups_is_a_control_page_keyed_ungrouped(groups) -> None:
    """A page of no group is a control page whose key says ungrouped."""
    plan = replace(w.layout.pages[0], groups=groups)
    _, pages = write_pages(w.model, (plan,), {})
    assert pages[plan.page].role is PageRole.CONTROL
    assert "ungrouped" in pages[plan.page].key


@pytest.mark.rule("G09-PAGE")
@pytest.mark.parametrize(
    "index",
    [pytest.param(0, marks=pytest.mark.rule("PAGE-REDRAW-MERGE"), id="PAGE-REDRAW-MERGE")],
)
def test_a_drawn_page_keeps_its_drawing_and_gains_the_marker_symbols(index) -> None:
    """The old area, wires and texts stay, the markers' symbols follow the old; an undrawn page is absent."""
    markers = tuple(layout_of(w.out, LinkMarker).values())
    first = list(w.drawn)[index]
    done = finish_drawings(w.out, {first: w.drawn[first]}, markers, LIBRARY, house().tints)
    old, new = w.drawn[first], done[first]
    assert list(done) == [first]
    assert (new.area, new.wires, new.texts) == (old.area, old.wires, old.texts)
    assert new.symbols[: len(old.symbols)] == old.symbols
    assert len(new.symbols) == len(old.symbols) + sum(m.page == first for m in markers)


@pytest.mark.rule("G13-LISTS-AND-VIEWS")
@pytest.mark.parametrize(
    ("reached", "mark"),
    [pytest.param(False, Shown.REFERENCE, marks=pytest.mark.rule("REFERENCE-ONLY-MARK"), id="REFERENCE-ONLY-MARK"), (True, Shown.DRAWN)],
)
def test_a_conductor_end_is_a_reference_only_when_a_marker_names_its_pin_and_no_wire_reaches_it(reached, mark) -> None:
    """A port row is always drawn; a conductor end is a reference when only a marker names its pin."""
    ctx = _context(SimpleNamespace(**vars(w), owner=SimpleNamespace(number=1)))  # ty: ignore[invalid-argument-type]  # SimpleNamespace stands for the owner-bearing context
    sym, pins = next((s, p) for s, p in ctx.pins.items() if any(q in ctx.ends for q, _ in p))
    port, pin = next((q, n) for q, n in pins if q in ctx.ends)
    ref, placed = PinRef(sym, pin), SimpleNamespace(sym=sym, page=1, pin_xy=[SimpleNamespace(pin=pin, x=0, y=0)])

    def shown(wired: list[Any], marked: list[Any]) -> set[Any]:
        layout = SimpleNamespace(wired=wired, annotations=SimpleNamespace(markers=[SimpleNamespace(end=e) for e in marked]))
        return {(s.field, s.shown) for s in _pins(replace(ctx, layout=layout, pins={sym: [(port, pin)]}), placed)}  # ty: ignore[invalid-argument-type]  # SimpleNamespace stands for the layout

    assert shown([(ref, 0)] if reached else [], [ref]) == {("port", Shown.DRAWN), ("conductor", mark)}
