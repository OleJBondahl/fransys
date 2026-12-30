"""Field case (R7529): nineteen or twenty relay coils, every A1 wired to one connector pin and every A2 to another, were refused.
A rerouted wire ended on the first coil bus it met, since its net also had a marker's lead at the goal, and never reached its pin."""

from typing import NamedTuple

import fransys as fr
import pytest
from _dd_core_c import joined
from _drawn_facts import pin_turn
from _drawn_pages import drawn_pages
from _factory import folded
from _model_build_cover import unit_document
from fransys.colours import BK

from fransys_model.layout import LinkMarker, layout_of


class _Board(NamedTuple):
    X1: fr.Device
    X2: fr.Device


class _Box(NamedTuple):
    pass


@folded
def _built(coils: int) -> fr.BuildResult:
    """One unit of `coils` relays and two connectors, each connector's plug wired to its own strip."""

    def relays(d):
        d.layout.profile(hide_unused_pins=True)
        x1, x2 = (d.device(t, "DEMO-CONN-4P", interface=True) for t in ("X1", "X2"))
        for i in range(1, coils + 1):
            coil = d.device(f"K{i}", "DEMO-RLY-2CO-24").coil
            fr.series(x1.x1[1], coil.A1, wire=fr.BUSBAR)
            fr.series(x2.x1[2], coil.A2, wire=fr.BUSBAR)
        return _Board(x1, x2)

    unit = fr.unit("demo-coil-relays", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")(relays)

    def box(c):
        c.layout.profile(hide_unused_pins=True)
        u = c.add(unit, "B1")
        for n, handle in ((1, u.X1), (2, u.X2)):
            plug = c.device(f"P{n}", "DEMO-HSG-4F")
            fr.mate(plug, handle)
            fr.series(c.terminal_strip(f"X{n}", "DEMO-TB-2.5", 1)[1].inner, plug.x1[n], wire=(BK, 0.5))
        return _Box()

    d = fr.design("demo_parts")
    cab = d.add(fr.unit("demo-coil-relays-box", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB", title="Box")(box), "U1")
    return fr.build(d, unit_document(cab))


@pytest.mark.parametrize("coils", [19, 20])
def test_every_conductor_is_accounted_for_and_every_a2_pin_reaches_x2_2(coils: int) -> None:
    built = _built(coils)
    assert [f.message for f in fr.check(built) if f.severity is fr.Severity.ERROR] == []
    symbols = [(page, s, dict(s.data)) for page, d in drawn_pages(built.model).items() for s in d.symbols]
    page, box = next((page, s) for page, s, data in symbols if data.get("designation") == "-X2")
    assert box.outline is not None
    pin2 = next(slot.removeprefix("marking.") for slot, text in box.slots if text == "2")  # the box names it "2" or "x1.2" by port id order
    x22 = (box.x + dict(box.offsets)[pin2], box.outline.y)
    a2 = pin_turn("operating-device", "out")  # A2
    pins = [(on, (s.x + a2.dx, s.y + a2.dy)) for on, s, _ in symbols if s.key == "operating-device"]
    marks = layout_of(built.model, LinkMarker)
    tags = [(m, marks[m.partner]) for m in marks.values() if "tag" in m.key]
    ends = [x22, *((a.x, a.y) for a, b in tags if a.page == b.page == page and joined(built.model, page, (b.x, b.y), x22))]
    assert len(pins) == coils
    assert [pin for on, pin in pins if on != page or not any(joined(built.model, page, pin, end) for end in ends)] == []
