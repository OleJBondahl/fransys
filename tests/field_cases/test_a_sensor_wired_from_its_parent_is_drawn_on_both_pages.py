"""Field case: a parent wires a sensor unit to the terminals of a cabinet unit on its own DC supply.
The sensor's own page was dropped, or its set refused: a pin of a set's own unit keeps its mark there, wired from above or not (REPLICA-SET)."""

from typing import Any, NamedTuple

import fransys as fr
import pytest
from _model_build_cover import unit_document

from fransys_model.layout import DrawingSet, Page, layout_of
from fransys_model.vocab.tables import units


class _Io(NamedTuple):
    io: Any


def _unit(name: str, body) -> fr.UnitDef[Any]:
    return fr.unit(f"demo-sensed-{name}", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")(body)


def _strip(u: fr.Design) -> _Io:
    xt, xq = u.terminal_strip("XT", "DEMO-TB-2.5", 3, interface=(1, 2, 3)), u.terminal_strip("XQ", "DEMO-TB-2.5", 3)
    u.dc_supply("24VS", plus=xq[1], minus=xq[2], voltage=24)
    for n in (1, 2, 3):
        fr.series(xq[n], xt[n], wire=("BK", 0.75))
    return _Io(xt)


def _connector(u: fr.Design) -> _Io:
    x, xq = u.device("X1", "DEMO-CONN-4P", interface=("x1",)), u.terminal_strip("XQ", "DEMO-TB-2.5", 2)
    u.dc_supply("24VS", plus=xq[1], minus=xq[2], voltage=24)
    fr.series(xq[1], x.x1[1], wire=("BK", 0.75))
    fr.series(xq[2], x.x1[2], wire=("BK", 0.75))
    return _Io(x.x1)


def _drawn(cabinet, wired: int) -> dict[str, Any]:
    """Each unit's page, the parent wiring `wired` sensor pins to the cabinet's first interface terminals or pins; no build ERROR."""

    def parent(u: fr.Design) -> _Io:
        cab = u.add(_unit("cab", cabinet), "C1").io
        b1 = u.add(_unit("field", lambda f: _Io(f.device("B1", "DEMO-PROX-PNP", interface=("power", "out")))), "S1").io
        for pin, n in ((b1.power[1], 1), (b1.power[3], 2), (b1.out[4], 3))[:wired]:
            fr.series(pin, cab[n], wire=("BK", 0.75))
        return _Io(b1)

    design = fr.design("demo_parts")
    result = fr.build(design, unit_document(design.add(_unit("parent", parent), "U1")))
    assert [f.code for f in fr.check(result) if f.severity is fr.Severity.ERROR] == []
    pages, sets = layout_of(result.model, Page), layout_of(result.model, DrawingSet)
    of_unit = ((sets[pages[p].drawing_set].unit, d) for p, d in result.drawings.items())
    return {units(result.model)[u].key[-2]: d for u, d in of_unit if u}


def _ends(drawing, box_title: str) -> int:
    """The wire ends on the top and bottom edges of the box titled `box_title`."""
    (box,) = (s.outline for s in drawing.symbols if s.title.endswith(box_title) and s.outline)
    ends = [(x, y) for wire in drawing.wires for x, y in (wire.points[0], wire.points[-1])]
    return len([1 for x, y in ends if box.x <= x <= box.x + box.w and y in (box.y, box.y + box.h)])


@pytest.mark.parametrize("wired", [2, 3], ids=["output unused", "output wired"])
def test_each_wire_the_parent_writes_to_the_sensor_stands_on_its_page_and_on_the_sensors_own(wired: int) -> None:
    drawn = _drawn(_strip, wired)
    assert [_ends(drawn[u], "-B1") for u in ("U1", "S1")] == [wired, wired]


def test_an_interface_pin_wired_only_inside_the_child_has_no_mark_on_the_parents_page() -> None:
    assert _ends(_drawn(_connector, 1)["U1"], "-X1") == 1
