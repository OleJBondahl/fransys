"""Field case: a PLC analog input channel with two pins, both wired to a two-pin header, built with hide_unused_pins on, in order and crossed.
The bug: with the switch on, the build gave SYMBOL_TERMINAL_MISSING for port '1' on symbol 'plc-channel'; without it the circuit built.
Fixed by layout-0112's views (no new decision), a lone PLC channel with two or more ports is a view too (read/views.py)."""

import fransys as fr
import pytest
from _drawn_pages import box_of
from _model_build_cover import unit_document


def _build(*, hide: bool, crossed: bool) -> fr.BuildResult:
    d = fr.design("demo_parts")
    cab = d.location("C1", "Cabinet")
    if hide:
        d.layout.profile(hide_unused_pins=True)
    module = d.device("K1", "DEMO-PLC-AI-4", location=cab)
    header = d.device("X1", "DEMO-CONN-2P", location=cab)
    first, second = ("2", "1") if crossed else ("1", "2")
    fr.series(header.x1[1], getattr(module.ai_1, first), wire=("WH", 0.5))
    fr.series(header.x1[2], getattr(module.ai_1, second), wire=("WH", 0.5))
    return fr.build(d, unit_document(cab))


def _channel_ports(result: fr.BuildResult) -> list[tuple[str, int, str]]:
    """Channel 1's ports of the module's box: its name, offset along the side and side."""
    box = box_of(result.model, "-K1")
    offsets, sides = dict(box.offsets), dict(box.sides)
    return [(n, offsets[n], side) for n, side in sides.items() if n.startswith("ai_1.")]


@pytest.mark.rule("STRAIGHT")
@pytest.mark.parametrize("crossed", [pytest.param(False, marks=pytest.mark.rule("CARD-PIN-PAIR"), id="CARD-PIN-PAIR"), True])
@pytest.mark.rule("CARD-PIN-PAIR")
def test_hiding_keeps_a_wired_channel_as_it_is(*, crossed: bool) -> None:
    """0 ERROR with the switch on, and channel 1's ports equal those of the build without it."""
    hidden = _build(hide=True, crossed=crossed)
    assert [f for f in hidden.findings if f.severity.name == "ERROR"] == []
    plain = _build(hide=False, crossed=crossed)
    assert len(_channel_ports(hidden)) == 2
    assert _channel_ports(hidden) == _channel_ports(plain)
