"""The cable pen's shapes are the toolkit's, placed where the grid says (CABLE-DRAWING)."""

import re
from decimal import Decimal

import pytest
from fransys_render._cable_pen import Pen
from fransys_render._numbers import printed_font_mm
from hypothesis import given
from hypothesis import strategies as st

from electrical_symbols import LIBRARY

_PEN = Pen(LIBRARY, module_mm=Decimal("2.5"), text_height_mm=Decimal("2.5"), pad_g=2, font_g=11, ink="black")
_MM = 2.5 / 8  # one grid unit
_FONT = float(_PEN.font_mm)
_ASCENT = LIBRARY.font.ascent / LIBRARY.font.units_per_em


def _attr(element: str, name: str) -> float:
    found = re.search(rf'\b{name}="([^"]+)"', element)
    assert found is not None
    return float(found.group(1))


def test_a_level_text_hangs_its_top_at_the_given_row() -> None:
    text = _PEN.text("pin", (8, 16), "A1")
    assert _attr(text, "x") == pytest.approx(8 * _MM, abs=1e-4)
    assert _attr(text, "y") == pytest.approx(16 * _MM + _FONT * _ASCENT, abs=1e-4)


@pytest.mark.rule("G13-LISTS-AND-VIEWS")
@pytest.mark.parametrize(("gx", "gy"), [pytest.param(8, 16, marks=pytest.mark.rule("CABLE-LABEL-SIDE"), id="CABLE-LABEL-SIDE")])
def test_an_upward_text_is_centred_on_its_point_and_turned_about_its_baseline(gx, gy) -> None:
    text = _PEN.upward_text("core", (gx, gy), "BU")
    x, y = _attr(text, "x"), _attr(text, "y")
    assert x == pytest.approx(gx * _MM - _FONT / 2 + _FONT * _ASCENT, abs=1e-4)
    assert y == pytest.approx(gy * _MM, abs=1e-4)
    assert f"rotate(-90 {x:g} {y:g})" in text
    assert 'text-anchor="middle"' in text


def test_a_dashed_outline_is_four_edges_and_a_solid_one_a_rect() -> None:
    dashed = _PEN.outline("end-box", (0, 0, 16, 8), dashed=True)
    assert dashed.count("<line") == 4
    assert dashed.count('stroke-dasharray="4 1"') == 4
    solid = _PEN.outline("end-box", (0, 0, 16, 8), dashed=False)
    assert solid.count("<rect") == 1
    assert "stroke-dasharray" not in solid


def test_a_wire_is_the_library_style_through_the_grid_points() -> None:
    drawn = _PEN.wire("core", ((0, 0), (8, 0), (8, 16)))
    assert 'points="0,0 2.5,0 2.5,5"' in drawn
    assert 'stroke-width="0.25"' in drawn


def test_the_block_is_padded_half_a_stroke() -> None:
    svg = _PEN.svg(16, 8, "")
    assert 'viewBox="-0.125 -0.125 5.25 2.75"' in svg


_CAPS = [Decimal(str(h)) for h in LIBRARY.font.heights.values()]


@given(cap=st.one_of(st.sampled_from(_CAPS), st.decimals(Decimal("0.5"), Decimal(10), places=3)))
def test_the_printed_em_equals_the_decimal_capital_over_ratio(cap: Decimal) -> None:
    assert printed_font_mm(LIBRARY, cap) == (cap / (Decimal(LIBRARY.font.cap_height) / Decimal(LIBRARY.font.units_per_em))).quantize(
        Decimal("0.0001")
    )
