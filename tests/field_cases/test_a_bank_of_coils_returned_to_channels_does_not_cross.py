"""Field case: eight relay coils in one bank, each A1 fed from a feed strip and each A2 wired to its own PLC output channel.
The bug: with the channel at A2 the coils kept their feed order, so the A2 returns crossed as nested staircases (14 crossings).
Fixed by layout-0208 (extends layout-0099), a coil that a PLC channel pin switches stands under that channel, in channel pin order."""

import itertools
from typing import Any

import fransys as fr
from _drawn_facts import symbol_subjects
from _drawn_pages import drawn_pages
from _factory import folded
from _model_build_cover import unit_document
from fransys.colours import BU

from electrical_symbols import GENERIC_BOX_KEY

COUNT = 8
PINS = tuple(f"CH{j:02d}-" for j in range(1, COUNT + 1))


@folded
def _result() -> Any:
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    with d.group("PLC", "Controller"):
        plc = d.device("A1", None, terminals=PINS, external=True)
    with d.group("G1", "Supply"):
        live = d.terminal_strip("X1", "DEMO-TB-2.5-TWIN", 4)
    with d.group("B", "Relay bank"):
        for i in range(COUNT):
            relay = d.device(f"K{i + 1}", "DEMO-RLY-2CO-24")
            fr.series(live[1 + i % 4].inner, relay.coil.A1, wire=(BU, 0.5))
            fr.series(getattr(plc, PINS[i]), relay.coil.A2, wire=(BU, 0.5))
    doc = unit_document(cab)
    return fr.build(d, doc)


def _built() -> Any:
    return _result().model


def _crosses(a: tuple[tuple[float, float], tuple[float, float]], b: tuple[tuple[float, float], tuple[float, float]]) -> bool:
    """Whether a horizontal and a vertical segment cross strictly inside both."""
    (a0, a1), (b0, b1) = a, b
    if (a0[1] == a1[1]) == (b0[1] == b1[1]):
        return False
    h, v = (a, b) if a0[1] == a1[1] else (b, a)
    (h0, h1), (v0, v1) = h, v
    return min(h0[0], h1[0]) < v0[0] < max(h0[0], h1[0]) and min(v0[1], v1[1]) < h0[1] < max(v0[1], v1[1])


def test_returns_to_channels_do_not_cross() -> None:
    """No two wires of the page cross: the feeds and the A2 returns share one page."""
    wires = [drawing.wires for drawing in drawn_pages(_built()).values()]
    assert any(wires)
    crossings = sum(
        _crosses(s, t)
        for page in wires
        for one, two in itertools.combinations(page, 2)
        for s in itertools.pairwise(one.points)
        for t in itertools.pairwise(two.points)
    )
    assert crossings == 0


def test_the_coils_stand_in_halves_above_and_below_the_controller_in_channel_order() -> None:
    """BOX-SIDES, owner 2026-10-18 "circuits above and below": the first half of the channels has its coils over the box, the rest under it,
    each half in channel order (R467 Q17)."""
    model = _built()
    symbols = [(page, s) for page, drawing in drawn_pages(model).items() for s in drawing.symbols]
    ((box_page, box),) = ((page, s) for page, s in symbols if s.key == GENERIC_BOX_KEY)
    coils = sorted((ps for ps in symbols if ps[1].key == "operating-device"), key=lambda ps: (ps[1].y > box.y, ps[1].x))
    assert [(page, s.y < box.y) for page, s in coils] == [(box_page, True)] * (COUNT // 2) + [(box_page, False)] * (COUNT // 2)
    coil_tags = [s.tag for s in symbol_subjects(model) if s.key == "operating-device"]
    assert coil_tags == [f"K{i + 1}" for i in range(COUNT)]


def test_no_wire_runs_over_a_reference() -> None:
    """R7297: a feed port holds two conductors and the column draws one from the other port; the marker stands on the free port."""
    assert [f.message for f in _result().findings if f.code == "WIRE_OVER_REFERENCE"] == []
