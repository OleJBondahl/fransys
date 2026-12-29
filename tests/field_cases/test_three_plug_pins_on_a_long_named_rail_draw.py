"""Field case (invented circuit): neighbouring plug pins on long rail names refused the whole drawing set (R6865)."""

import itertools

import fransys as fr
import pytest
from _model_build_cover import cabinet_document
from fransys.colours import BK, RD


@pytest.mark.parametrize("pins", ["GGG", "GGGG", "PPP", "PPPP", "PPG", "SG", "SGGG", "SSG"])
def test_long_rail_names_on_neighbouring_plug_pins_draw_clear(pins: str) -> None:
    built = _built(pins)
    assert built.drawings
    assert not {f.code for f in built.findings} & {"PLACEMENT_PROBLEM", "DRAWN_READ_INCOMPLETE", "DRAWING_SET_REFUSED", "OVERLAP", "TEXT_HIDES_TEXT"}


def test_a_side_of_a_pin_that_no_name_reaches_takes_no_room() -> None:
    """A ground prints its name left of the pin: two neighbours stand a name and the clearance apart, not the name and the body."""
    drawn = [s for page in _built("GGG").drawings.values() for s in page.symbols if s.texts]
    plug = max(drawn, key=lambda s: len(s.offsets))
    xs = sorted(dict(plug.offsets).values())
    assert [b - a for a, b in itertools.pairwise(xs)] == [56, 56]


def _built(pins: str) -> fr.BuildResult:
    d = fr.design("demo_parts", location="CAB")
    cab = d.location("CAB", "Cabinet")
    d.layout.profile(hide_unused_pins=True)
    plus, minus = "24VSENSOR", "0VSENSOR"
    with d.group("SUP", "Supply"):
        strip = d.terminal_strip("X1", "DEMO-TB-2.5", description="Supply")
        high, low = strip.run(plus, 8, bridged=True), strip.run(minus, 8, bridged=True)
        psu = d.device("T1", "DEMO-PSU-24")
    fr.series(getattr(psu.output, "-"), low, wire=(BK, 4))
    fr.series(getattr(psu.output, "+"), high, wire=(RD, 2.5))
    d.dc_supply("S", psu.output, plus=getattr(psu.output, "+"), minus=getattr(psu.output, "-"), names=(plus, minus))
    other = (d.terminal_strip("X2", "DEMO-TB-2.5").run("B+", 1)[1], d.terminal_strip("X4", "DEMO-TB-2.5").run("B-", 1)[1])
    d.dc_supply("Bus", plus=other[0], minus=other[1], voltage=48, names=("B+", "B-"))  # a second supply names the first one's rails
    with d.group("S1", "Sensor") as group:
        plug = d.device("P1", "DEMO-PLUG-8")
        for number, kind in enumerate(pins, 1):
            if kind == "P":
                fr.series(high, plug.x1[number], wire=(RD, 0.5))
            elif kind == "G":
                fr.series(plug.x1[number], low, wire=(BK, 0.5))
            else:  # a signal wire: the rail name of the pin after it must not reach under its reference
                signal = d.terminal_strip(f"X9{number}", "DEMO-TB-2.5").run(f"SIG{number}", 1)[1]
                fr.series(signal, plug.x1[number], wire=(BK, 0.5))
    fr.layout.sheet(group)
    return fr.build(d, cabinet_document(cab))
