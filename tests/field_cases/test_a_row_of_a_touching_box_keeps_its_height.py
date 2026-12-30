"""Field case: a touching box keeps its row's height, and room held for a label above a symbol stays open to wires (ROUTING)."""

from itertools import pairwise
from typing import NamedTuple

import fransys as fr
import pytest
from _drawn_pages import drawn_pages, markers_in
from _touching import boxes
from fransys.colours import BU

from fransys_layout.core.geometry import overlaps
from fransys_layout.core.values import Box


class _One(NamedTuple):
    X: fr.Device


def _unit(name: str, body) -> fr.UnitDef[_One]:
    return fr.unit(f"demo-chain-{name}", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")(body)


def _board(mpn: str) -> fr.UnitDef[_One]:
    return _unit(f"board-{mpn}", lambda u: _One(u.device("J1", mpn, interface=True)))


def _chains(u: fr.Design) -> _One:
    for g in range(1, 4):
        plug, wide, relay = u.device(f"X{g}1", "DEMO-CONN-2P"), u.device(f"X{g}2", "DEMO-HSG-4F"), u.device(f"K{g}", "DEMO-RLY-2CO-24")
        fr.mate(plug, u.add(_board("DEMO-CONN-2P"), f"U{g}1").X)
        fr.mate(wide, u.add(_board("DEMO-CONN-4P"), f"U{g}2").X)
        for pin in (1, 2):
            fr.series(wide.x1[pin + 2], plug.x1[pin], wire=(BU, 0.5))
        fr.series(wide.x1[1], relay.coil, wide.x1[2], wire=(BU, 0.5))
        u.unused(relay.co_1, relay.co_2)
    return _One(wide)


def _bare(u: fr.Design) -> _One:
    for g in range(1, 10):
        fr.mate(plug := u.device(f"X{g}", "DEMO-HSG-4F"), u.add(_board("DEMO-CONN-4P"), f"U{g}").X)
    return _One(plug)


def _fed(u: fr.Design) -> _One:
    """Six plugs, each on its board, all wired to one tall input module that also reads a button."""
    module = u.device("K1", "DEMO-PLC-DI-16")
    fr.series(u.terminal_strip("X0", "DEMO-TB-2.5")[1], u.device("S1", "DEMO-PB-NO"), module.di_16, wire=(BU, 0.5))
    for g in range(1, 7):
        fr.mate(plug := u.device(f"X{g}", "DEMO-CONN-2P"), u.add(_board("DEMO-CONN-2P"), f"U{g}").X)
        fr.series(plug.x1[1], getattr(module, f"di_{2 * g - 1}"), wire=(BU, 0.5))
        fr.series(getattr(module, f"di_{2 * g}"), plug.x1[2], wire=(BU, 0.5))
    return _One(plug)


def _strips(u: fr.Design) -> _One:
    """Twelve plugs, each on its board and wired pin by pin to its own terminal strip."""
    for g in range(1, 13):
        strip = u.terminal_strip(f"X{100 + g}", "DEMO-TB-2.5", 4)
        fr.mate(plug := u.device(f"X{g}", "DEMO-HSG-4F"), u.add(_board("DEMO-CONN-4P"), f"U{g}").X)
        for pin in (1, 2, 3, 4):
            fr.series(strip[pin].outer, plug.x1[pin], wire=(BU, 0.5))
    return _One(plug)


def _hung(u: fr.Design) -> _One:
    """A plug on its board beside a controller with two plugs on its pins: the row they share is as wide as the plugs make it."""
    strip = u.terminal_strip("X9", "DEMO-TB-2.5", 2)
    fr.mate(plug := u.device("X1", "DEMO-HSG-4F"), u.add(_board("DEMO-CONN-4P"), "U1").X)
    for pin in (1, 2):
        relay = u.device(f"K{pin}", "DEMO-RLY-2CO-24")
        fr.series(plug.x1[pin], relay.coil, strip[1].outer, wire=(BU, 0.5))
        u.unused(relay.co_1, relay.co_2)
    host, relay = u.device("KE1", "DEMO-CTRL-26"), u.device("K3", "DEMO-RLY-2CO-24")
    outs = iter([getattr(host.out, f"OUT{i:02d}") for i in range(1, 27)])
    for name, pins in (("X2", 4), ("X3", 1)):
        hung = u.device(name, "DEMO-HSG-4F")
        for pin in range(1, pins + 1):
            fr.series(next(outs), hung.x1[pin], wire=(BU, 0.5))
    fr.series(next(outs), relay.coil, strip[1].outer, wire=(BU, 0.5))
    u.unused(relay.co_1, relay.co_2, *outs)
    return _One(plug)


@pytest.mark.rule("BOX-BY-ITS-PINS")
@pytest.mark.parametrize("body", [_chains, _bare, _fed, _strips, _hung])
def test_a_row_of_a_touching_box_keeps_its_height(body) -> None:
    d = fr.design("demo_parts")
    box = d.add(_unit("box", body), "JB")
    result = fr.build(d, fr.document("box", box, pages=(fr.PageKind.SCHEMATIC,)))
    assert [f.code for f in result.findings if f.severity is not fr.Severity.INFO] == []
    if body not in (_chains, _hung):  # the plugs of neighbouring boards share their rows, on one page
        assert len(drawn_pages(result.model)) == 1


def _crossed(u: fr.Design) -> _One:
    """Two input modules on two pages: `-K1`'s pin 2 is wired to the other, so its reference stands above `-K1`."""
    one, two = u.device("K1", "DEMO-PLC-DI-16"), u.device("K2", "DEMO-PLC-DI-16")
    fr.series(u.terminal_strip("X0", "DEMO-TB-2.5")[1], u.device("S1", "DEMO-PB-NO"), one.di_16, wire=(BU, 0.5))
    for g, module, pin in [(g, one, 2 * g + 1) for g in range(1, 6)] + [(20 + g, two, 2 * g - 1) for g in range(1, 8)]:
        fr.mate(plug := u.device(f"X{g}", "DEMO-CONN-2P"), u.add(_board("DEMO-CONN-2P"), f"U{g}").X)
        fr.series(plug.x1[1], getattr(module, f"di_{pin}"), wire=(BU, 0.5))
        fr.series(getattr(module, f"di_{pin + 1}"), plug.x1[2], wire=(BU, 0.5))
    fr.series(one.di_2, two.di_15, wire=(BU, 0.5))
    return _One(one)


def _hull(points) -> Box:
    xs, ys = zip(*points, strict=True)
    return Box(min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))


def _module_page(body):
    """The page that draws `-K1`, its box points, and each wire segment with its wire."""
    d = fr.design("demo_parts")
    box = d.add(_unit("box", body), "JB")
    result = fr.build(d, fr.document("box", box, pages=(fr.PageKind.SCHEMATIC,)))
    assert [f.code for f in result.findings if f.severity is not fr.Severity.INFO] == []
    page, heads = next((page, heads) for page, heads in boxes(result) if "-K1" in heads)
    return page, heads, [(w, _hull(ab)) for w in page.wires for ab in pairwise(w.points)]


@pytest.mark.rule("ROUTING")
def test_wires_pass_a_marker_that_keeps_its_place_in_the_room_above_its_symbol() -> None:
    page, heads, parts = _module_page(_crossed)
    k1, marks = _hull(heads["-K1"].values()), [(m, m.outline) for m in markers_in(page) if m.outline]
    above = min(o.y for m, o in marks if (m.x, m.y) in heads["-K1"].values() and m.y == k1.y)
    assert any(overlaps(run, Box(k1.x, above, k1.w, k1.y - above)) for _, run in parts if not run.h)
    assert not [(o, run) for _, o in marks for _, run in parts if overlaps(o, run)]


@pytest.mark.rule("ROUTING")
def test_one_wire_alone_runs_under_a_plug_of_a_module_and_none_becomes_a_reference() -> None:
    page, heads, parts = _module_page(_fed)
    plugs = [_hull(pins.values()) for head, pins in heads.items() if head.startswith("-X")]
    assert not markers_in(page)
    under = {w.id for w, run in parts if not run.h and any(overlaps(run, Box(p.x, p.y + p.h, p.w, page.area.h)) for p in plugs)}
    assert under == {w.id for w in page.wires if heads["-K1"]["di_11.11"] in (w.points[0], w.points[-1])}
