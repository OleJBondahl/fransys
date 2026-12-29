"""Field case: lamps cabled to the pins of one board connector, two at one pin or one at each of several.
The bug: lamps in parallel on a joint drawn in another set folded onto it, and a wire joined two nets.
Fixed by R5572: a tree folds only where its members share the nets of the span they join."""

from itertools import pairwise
from typing import Any, NamedTuple

import fransys as fr
import pytest
from _factory import folded
from _field_designs import fc_unit
from _model_build_cover import unit_document
from fransys.colours import BK


class _Io(NamedTuple):
    X1: fr.Device


class _Open(NamedTuple):
    pass


@fc_unit("demo-board", title="Relay board")
def _board(u: Any) -> _Io:
    pcb = u.device("A1", "DEMO-PCB-IO")
    x = u.device("X1", "DEMO-HSG-4F", parent=pcb, interface=True, contacts="DEMO-CRIMP-F")
    k1, k2 = (u.device(k, "DEMO-LAMP-24", parent=pcb) for k in ("K1", "K2"))
    for pin, end in ((1, k1.lamp[1]), (2, k1.lamp[2]), (3, k2.lamp[1]), (4, k2.lamp[2])):
        fr.series(x.x1[pin], end, wire=(BK, 0.5))
    return _Io(x)


@folded
def _built(pins: tuple[int, ...]) -> fr.BuildResult:
    @fc_unit("demo-cab", title="Cabinet")
    def cab(u: Any) -> _Open:
        b = u.add(_board, "U1")
        lamps = [u.device(f"H{n}", "DEMO-LAMP-24") for n in range(1, len(pins) + 1)]
        for n, (pin, lamp) in enumerate(zip(pins, lamps, strict=True), 1):
            u.cable(f"W{n}", "DEMO-CBL-4G1.5", length_m=1).core(1, b.X1.x1[pin], lamp.lamp[1])
        for a, c in pairwise(lamps):
            fr.series(a.lamp[2], c.lamp[2], wire=(BK, 0.5))
        return _Open()

    d = fr.design("demo_parts")
    d.add(cab, "C1", location=None)
    return fr.build(d, unit_document("demo-cab"))


@pytest.mark.parametrize("pins", [(1, 1), (1, 2), (1, 2, 3, 4)], ids=["two_at_1", "12", "all4"])
def test_every_lamps_lead_is_drawn_and_read_back(pins: tuple[int, ...]) -> None:
    """No connection is undrawn and no reference unreadable, in the build and in its read-back."""
    result = _built(pins)
    bad = {"CONNECTION_NOT_DRAWN", "REFERENCE_NOT_READABLE", "DRAWING_SHORTS_NODES"}
    assert {f.code for f in (*result.findings, *fr.check(result))} & bad == set()
