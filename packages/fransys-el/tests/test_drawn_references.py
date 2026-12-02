"""REFERENCE_NOT_READABLE on a small model's finished drawings, no build, one fault planted per test (READER-T1, R3164 S2; tier T2)."""

from dataclasses import replace
from typing import Any

import pytest
from _drawn_built import Built, built_of
from fransys_el import drawn_references
from fransys_el.drawn_netlist import is_marker
from ring_cases import bank_model, box_kit

from electrical_symbols import LIBRARY, MARKER_SLOT
from fransys_layout.symbols import frame_cell
from fransys_model.derive import (
    reference_targets,
)
from fransys_model.layout import LinkMarker, Page, StarKind, layout_of, sheet_format_of


@pytest.fixture(scope="module")
def bank20():
    model = bank_model(20)
    with pytest.MonkeyPatch.context() as patch:
        return built_of(model, box_kit(model), patch)


def _reference_symbol(built: Built) -> tuple[Any, Any]:
    """The page and drawn symbol of the first reference marker `reference_targets` names."""
    markers = layout_of(built.model, LinkMarker)
    for (page, _), ends in reference_targets(built.model).items():
        for marker, _, _, text in ends:
            for symbol in built.drawings[page].symbols:
                if symbol.ports[:1] == (markers[marker].port.value,) and (MARKER_SLOT, text) in symbol.slots:
                    return page, symbol
    pytest.fail("no drawn reference marker in the bank of 20")


def _with(built: Built, page: Any, old: Any, **fields: Any) -> dict[Any, Any]:
    return built.patched(page, symbols=tuple(replace(s, **fields) if s is old else s for s in built.drawings[page].symbols))


@pytest.mark.rule("READ-REFERENCES")
def test_a_marker_printing_another_text_than_derives_is_reference_not_readable(bank20):
    """R2: the drawn text is compared whole with `marker_text`; any other text is REFERENCE_NOT_READABLE."""
    page, symbol = _reference_symbol(bank20)
    assert bank20.count("REFERENCE_NOT_READABLE") == 0
    assert bank20.count("REFERENCE_NOT_READABLE", _with(bank20, page, symbol, slots=((MARKER_SLOT, dict(symbol.slots)[MARKER_SLOT] + " x"),))) == 1


@pytest.mark.rule("READ-REFERENCES")
def test_a_marker_drawn_in_another_frame_cell_than_the_stored_one_is_reference_not_readable(bank20):
    """R2: the stored cell must equal `frame_cell` of the drawn point."""
    page, symbol = _reference_symbol(bank20)
    sheet = sheet_format_of(bank20.model, layout_of(bank20.model, Page)[page].sheet_format)
    moved = symbol.x - 480 if symbol.x > 480 else symbol.x + 480
    assert frame_cell(LIBRARY, sheet, moved, symbol.y) != frame_cell(LIBRARY, sheet, symbol.x, symbol.y)
    assert bank20.count("REFERENCE_NOT_READABLE", _with(bank20, page, symbol, x=moved)) == 1


@pytest.mark.rule("READ-REFERENCES")
def test_one_number_naming_two_groups_in_one_drawing_set_is_reference_not_readable(bank20, monkeypatch: pytest.MonkeyPatch):
    """R2: every `#n` of a set names one group; here all ends claim number 1, so each set's other groups collide with it."""
    real = reference_targets(bank20.model)
    renumbered = {key: tuple((marker, 1, group, text) for marker, _, group, text in ends) for key, ends in real.items()}
    monkeypatch.setattr(drawn_references, "reference_targets", lambda _: renumbered)
    assert bank20.count("REFERENCE_NOT_READABLE") > 0
    assert any("names" in message for message in bank20.messages("REFERENCE_NOT_READABLE", bank20.drawings))


@pytest.mark.rule("DRAWN-NETLIST")
def test_a_marker_whose_partner_is_not_drawn_is_unreadable(bank20):
    net = bank20.netlist()
    for page, part in net.pages.items():
        marks = [s for s in part.drawing.symbols if is_marker(s) and (r := net.records.get(s.id.rpartition(":")[2])) and r.star is not StarKind.OFF]
        if marks:
            kept = tuple(s for s in part.drawing.symbols if s is not marks[0])
            assert bank20.count("REFERENCE_NOT_READABLE", bank20.patched(page, symbols=kept)) > bank20.count("REFERENCE_NOT_READABLE")
            return
    pytest.fail("no paired reference marker in the bank of 20")
