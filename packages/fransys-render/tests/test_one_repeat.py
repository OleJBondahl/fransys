"""Layout and render repeat a multi-pole symbol through one function (MULTIPOLE-P3A)."""

import pytest
from fransys_el import style
from fransys_render.draw import svg

from electrical_symbols import LIBRARY
from fransys_layout.core.values import Size
from fransys_layout.drawing import Drawing, DrawnSymbol, port_points
from fransys_layout.symbols import shape


@pytest.fixture
def repeat_calls(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    calls: list[int] = []
    real = shape.repeat

    def spy(symbol, poles, **kwargs):
        calls.append(poles)
        return real(symbol, poles, **kwargs)

    monkeypatch.setattr(shape, "repeat", spy)
    return calls


def _gang() -> DrawnSymbol:
    return DrawnSymbol(id="s", key="make-contact", x=0, y=0, orient="R0", poles=3)


def test_layout_repeats_through_the_symbols_layer(repeat_calls: list[int]):
    port_points(_gang(), LIBRARY)
    assert repeat_calls == [3]


def test_render_repeats_through_the_symbols_layer(repeat_calls: list[int]):
    svg(Drawing(Size(800, 400), (_gang(),), (), library_version="v", texts=(), outlines=()), LIBRARY, style(LIBRARY, muted="grey"))
    assert repeat_calls == [3]
