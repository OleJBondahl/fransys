"""Field case: a cabinet unit's field cables land straight on a PLC channel, a relay coil or a supply output, with no strip between.
The bug: BOUNDARY_KIND (ERROR) rejected any non-terminal, non-connector boundary, and UNIT_BOUNDARY_BYPASSED followed without the mark.
Fixed by model-0188 (amending model-0038 U3), any function may be a unit's boundary."""

import tempfile
from pathlib import Path
from typing import TYPE_CHECKING, Any, NamedTuple

import fransys as fr
import pytest
from _model_build_cover import CABINET_PAGES

if TYPE_CHECKING:
    from fransys_layout.drawing import DrawnOutline, DrawnSymbol

_UNIT: dict[str, Any] = {
    "revision": 1,
    "interface_version": 1,
    "date": "2026-01-01",
    "text": "first",
    "by": "AB",
}
_BAD = {"BOUNDARY_KIND", "UNIT_BOUNDARY_BYPASSED"}


class _Open(NamedTuple):
    pass


class _Plc(NamedTuple):
    AI1: Any


class _Relay(NamedTuple):
    K1: Any


class _Supply(NamedTuple):
    T1: Any


@fr.unit("demo-plc-cab", **_UNIT)
def _plc_cab(u: Any) -> _Plc:
    return _Plc(u.device("KE1", "DEMO-PLC-AI-4", interface=("ai_1",)))


@fr.unit("demo-relay-cab", **_UNIT)
def _relay_cab(u: Any) -> _Relay:
    return _Relay(u.device("K1", "DEMO-RLY-2CO-24", interface=("coil",)))


@fr.unit("demo-supply-cab", **_UNIT)
def _supply_cab(u: Any) -> _Supply:
    return _Supply(u.device("T1", "DEMO-PSU-24", interface=("output",)))


@fr.unit("demo-pole-cab", **_UNIT)
def _pole_cab(u: Any) -> _Relay:
    return _Relay(u.device("K1", "DEMO-RLY-4CO-24", interface=("co_2",)))


@fr.unit("demo-fed-cab", **_UNIT)
def _fed_cab(u: Any) -> _Supply:
    t1 = u.device("T1", "DEMO-PSU-24", interface=("output",))
    x9 = u.terminal_strip("X9", "DEMO-TB-2.5", 2)
    fr.series(t1.input.L, x9.run("L1", 1, rail=fr.L1)[1].inner, wire=("BK", 0.5))
    fr.series(t1.input.N, x9.run("N", 1, rail=fr.N)[1].inner, wire=("BU", 0.5))
    return _Supply(t1)


@fr.unit("demo-skid", **_UNIT)
def _skid(u: Any) -> _Plc:
    return _Plc(u.add(_plc_cab, "U2").AI1)


def _wire_plc(c: Any, io: _Plc) -> None:
    field = c.device("X1", "DEMO-CONN-2P")
    fr.series(field.x1[1], io.AI1.ai_1[1], wire=("WH", 0.5))
    fr.series(field.x1[2], io.AI1.ai_1[2], wire=("WH", 0.5))


def _wire_relay(c: Any, io: _Relay) -> None:
    field = c.device("X1", "DEMO-CONN-2P")
    fr.series(field.x1[1], io.K1.coil.A1, wire=("WH", 0.5))
    fr.series(field.x1[2], io.K1.coil.A2, wire=("WH", 0.5))


def _wire_supply(c: Any, io: _Supply) -> None:
    lamp = c.device("H1", "DEMO-LAMP-24")
    fr.series(lamp.lamp[1], getattr(io.T1.output, "+"), wire=("WH", 0.5))
    fr.series(lamp.lamp[2], getattr(io.T1.output, "-"), wire=("WH", 0.5))


def _wire_pole(c: Any, io: _Relay) -> None:
    lamp = c.device("H1", "DEMO-LAMP-24")
    fr.series(lamp.lamp[1], getattr(io.K1.co_2, "24"), wire=("WH", 0.5))


_CASES = {
    "plc channel": (_plc_cab, _wire_plc),
    "relay coil": (_relay_cab, _wire_relay),
    "supply output": (_supply_cab, _wire_supply),
    "later pole": (_pole_cab, _wire_pole),
    "supply fed inside": (_fed_cab, _wire_supply),
    "nested plc channel": (_skid, _wire_plc),
}


def _container(unit: Any, wire: Any) -> fr.Design:
    @fr.unit("demo-container", **_UNIT)
    def container(c: Any) -> _Open:
        wire(c, c.add(unit, "U1"))
        return _Open()

    d = fr.design("demo_parts")
    d.add(container, "C1", location=None)
    return d


@pytest.mark.parametrize("case", sorted(_CASES))
def test_a_direct_landing_on_any_function_builds_clean(case: str) -> None:
    unit, wire = _CASES[case]
    codes = {f.code for f in fr.build(_container(unit, wire)).findings}
    assert codes & _BAD == set()
    assert [f.code for f in fr.build(_container(unit, wire)).findings if f.severity.name == "ERROR"] == []


@pytest.mark.parametrize("case", ["plc channel", "nested plc channel"])
def test_a_pin_column_hanging_under_a_framed_box_clears_the_frame(case: str) -> None:
    """The column stands off the box's grown footprint, so the unit's frame has room (place_y._attach_y)."""
    unit, wire = _CASES[case]
    assert "OUTLINE_NO_ROOM" not in {f.code for f in fr.build(_container(unit, wire)).findings}


# each case's frame title, the symbol the frame holds and that symbol's pin markings (R5649)
_FRAMED = {
    "plc channel": ("-U1  demo-plc-cab", "generic-box", list("12345678")),
    "nested plc channel": ("-U1-U2  demo-plc-cab", "generic-box", list("12345678")),
    "relay coil": ("-U1  demo-relay-cab", "operating-device", ["A1", "A2"]),
    "supply output": ("-U1  demo-supply-cab", "generic-box", ["+", "-", "L", "N"]),
    "later pole": ("-U1  demo-pole-cab", "change-over-contact", ["21", "22", "24"]),
    "supply fed inside": ("-U1  demo-fed-cab", "generic-box", ["+", "-", "L", "N"]),
}


def _inside(symbol: DrawnSymbol, frame: DrawnOutline) -> bool:
    xs, ys = zip(*frame.points, strict=True)
    box = symbol.outline
    return box is not None and bool(min(xs) <= box.x and box.x + box.w <= max(xs) and min(ys) <= box.y and box.y + box.h <= max(ys))


def _built(unit: Any, wire: Any) -> fr.BuildResult:
    root = Path(tempfile.mkdtemp())
    (root / "c.md").write_text("# c\n", encoding="utf-8")
    cover = fr.document("demo-container", "demo-container", pages=CABINET_PAGES, cover=root / "c.md")
    return fr.build(_container(unit, wire), cover)


@pytest.mark.parametrize("case", sorted(_CASES))
def test_the_container_page_frames_the_boundary_functions_own_symbol(case: str) -> None:
    """One container page frames the unit under its printed title, and the frame holds that symbol alone."""
    result = _built(*_CASES[case])
    title, key, markings = _FRAMED[case]
    title = f"{title} rev 1.1"
    framed = [(d, o) for d in result.drawings.values() for o in d.outlines if o.label and o.label.text == title]
    assert len(framed) == 1, f"expected one frame titled '{title}', found {len(framed)}"
    ((page, frame),) = framed
    assert [(s.key, sorted(v for _, v in s.slots)) for s in page.symbols if _inside(s, frame)] == [(key, markings)]
    if case == "supply fed inside":  # a pin wired only inside has no mark, stub or wire text on the parent page (R7409)
        assert sorted(s.key for s in page.symbols) == ["generic-box", "lamp", "wire-marking", "wire-marking"]


class _Inner(NamedTuple):
    P1: Any
    X1: Any


@fr.unit("demo-inner-cab", **_UNIT)
def _inner_cab(u: Any) -> _Inner:
    p1, x1 = u.device("P1", "DEMO-LAMP-24", interface=("lamp",)), u.terminal_strip("X1", "DEMO-TB-2.5", 1, interface=True)
    x9 = u.terminal_strip("X9", "DEMO-TB-2.5", 2)
    fr.series(p1.lamp[1], x9.run("24V", 1, rail=fr.L_PLUS)[1].inner, x1[1].inner, wire=("BK", 0.5))
    fr.series(p1.lamp[2], x9.run("GND", 1, rail=fr.M)[1].inner, wire=("BU", 0.5))
    return _Inner(p1, x1)


def _wire_inner(c: Any, io: _Inner) -> None:
    fr.series(io.X1[1].outer, c.device("H1", "DEMO-LAMP-24").lamp[1], wire=("WH", 0.5))
    fr.series(io.P1.lamp[2], c.terminal_strip("X7", "DEMO-TB-2.5", 1).run("GND", 1, rail=fr.M)[1].inner, wire=("BU", 0.75))


def test_a_pin_wired_only_inside_is_bare_on_the_parent_page() -> None:
    """R7409: no mark or inner wire text at P1:1 and X1's inner side; P1:2, also wired by the parent, keeps its ground mark."""
    (page,) = [d for d in _built(_inner_cab, _wire_inner).drawings.values() if d.outlines]
    assert sorted(s.key for s in page.symbols) == ["ground", "lamp", "lamp", "power-supply", "power-supply", "terminal", "wire-marking"]
