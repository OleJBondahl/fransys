"""Field case: two plugs mated to a nested unit's connectors, pins 1-3 of both wired to the same pins of one device (KI-1069).
The bug: CONNECTION_NOT_DRAWN on the plugs' pins and the device pin, though each mated pin owes an OFF stub. Anchors KI-1090: INK_WITHOUT_CONDUCTOR.
Fixed at the root (R2578): `cut_loss.whole` and `restood`, called from `widen._stand` after the losses; up to three sibling plugs (R2580)."""

from dataclasses import replace
from functools import cache
from typing import Any, NamedTuple

import fransys as fr
import pytest
from _field_designs import fc_unit
from _model_build_cover import unit_document
from fransys.colours import BU
from fransys_el import lay_out_core, symbol_kit
from fransys_el.drawn_netlist import drawn_netlist, with_lines
from fransys_el.drawn_nets import not_drawn_findings
from fransys_el.drawn_references import reference_findings

from electrical_symbols import LIBRARY, MARKER_SLOT
from fransys_model.derive import port_designation
from fransys_model.kernel import UnionFind

_ORDER = ("a.A1", "a.A2", "b.B1", "b.B2", "c.C1", "c.C2")


class _Io2(NamedTuple):
    x1: fr.Device
    x4: fr.Device


class _Io3(NamedTuple):
    x1: fr.Device
    x4: fr.Device
    x7: fr.Device


def _joined_connectors(u: fr.Design, pairs: tuple[tuple[str, str], ...]) -> tuple[fr.Device, ...]:
    """Each (interface, inner) connector pair of `pairs` wired pin for pin to an inner one, which the parent's plug mates through."""
    outer: list[fr.Device] = []
    for name, inner_name in pairs:
        outer.append(u.device(name, "MATE-CONN-6", interface=True))
        inner = u.device(inner_name, "MATE-CONN-6")
        for pin in "123456":
            fr.series(outer[-1][pin], inner[pin], wire=(BU, 0.5))
    return tuple(outer)


@fc_unit("mate-child")
def _child(u: fr.Design) -> _Io2:
    return _Io2(*_joined_connectors(u, (("X1", "X2"), ("X4", "X5"))))


@fc_unit("mate-child-three")
def _child_three(u: fr.Design) -> _Io3:
    return _Io3(*_joined_connectors(u, (("X1", "X2"), ("X4", "X5"), ("X7", "X8"))))


class _Open(NamedTuple):
    """A unit with no boundary device to hand back."""


@cache
def _built(*, plugs: int, pins: int) -> fr.BuildResult:
    @fc_unit("mate-parent")
    def parent(u: fr.Design) -> _Open:
        child = u.add(_child_three if plugs == 3 else _child, "U2")
        multi = u.device("U9", "MATE-MULTI")
        plug_list = []
        for n, end in enumerate(child[:plugs]):
            plug_list.append(u.device(None, "MATE-CONN-6", name=f"plug{n}"))
            fr.mate(plug_list[-1], end)
            for pin, spec in enumerate(_ORDER[:pins], 1):
                fn, port = spec.split(".")
                if plugs == 2:
                    fr.series(plug_list[-1][str(pin)], getattr(multi, fn)[port], wire=(BU, 0.5))
        if plugs == 3:  # a chain device pin, plug0, plug1, plug2: no pin takes more than two conductors
            for pin, spec in enumerate(_ORDER[:pins], 1):
                fn, port = spec.split(".")
                fr.series(getattr(multi, fn)[port], *(plug[str(pin)] for plug in plug_list), wire=(BU, 0.5))
        return _Open()

    d = fr.design("demo_parts", "mate_parts")
    top = d.add(parent, "U1")
    return fr.build(d, unit_document(top))


@pytest.mark.parametrize(("plugs", "pins"), [(2, 3), (2, 5), (2, 6), (3, 2), (3, 3)])
def test_mated_plugs_wired_to_the_same_pins_of_one_device_draw_every_end(plugs: int, pins: int) -> None:
    """KI-1069 (R2578, R2580): the ends of every sibling plug are drawn, and no stub names a far end that has no conductor."""
    codes = {f.code for f in _built(plugs=plugs, pins=pins).findings}
    assert codes.isdisjoint({"CONNECTION_NOT_DRAWN", "PLACEMENT_PROBLEM"})


def test_the_child_page_joins_only_the_pins_its_own_conductors_join() -> None:
    """KI-1090 (R2578): on the child's page X1:1-X2:1 and X4:1-X5:1 are two wires; the plugs and U9 join them on the parent's page only."""
    result = _built(plugs=2, pins=3)
    net = drawn_netlist(result.model, symbol_kit(result.model, LIBRARY), result.drawings, (), LIBRARY)
    at = {port_designation(result.model, net.ids[key]): dict(placed) for key, placed in net.placed.items()}
    page = next(iter(at["-U1-U2-X2:1"]))
    ink = UnionFind()
    for edge in net.pages[page].graph.edges:
        ink.union(*edge)
    root = {name: ink.find(at[f"-U1-U2-{name}:1"][page]) for name in ("X1", "X2", "X4", "X5")}
    assert root["X1"] == root["X2"] != root["X4"] == root["X5"]


@pytest.mark.rule("MATE-REFERENCE")
def test_a_mate_stub_moved_onto_another_pins_mating_point_leaves_its_pin_undrawn(monkeypatch: pytest.MonkeyPatch) -> None:
    """KI-1534 (R4134): J2:2's stub on J1:2's mating point is on ink of its net, yet stands at no mating port of J2:2: its end is not drawn."""
    caught: list[Any] = []
    original, lines_of = lay_out_core.drawn_netlist, lay_out_core.with_lines
    made: list[Any] = []
    monkeypatch.setattr(lay_out_core, "drawn_netlist", lambda *args: caught.append(args) or made.append(original(*args)) or made[-1])
    monkeypatch.setattr(lay_out_core, "with_lines", lambda net, laid, kit, lines: caught.append(lines) or lines_of(net, laid, kit, lines))
    result = _built.__wrapped__(plugs=2, pins=4)
    (laid, kit, _, markers, _), lines = caught

    def read(drawings: Any) -> tuple[int, int]:
        """Its not-drawn ends (the core's carriers stand for the layout's ends) and the ink verifier's unreadable stubs."""
        net = with_lines(drawn_netlist(laid, kit, drawings, markers, LIBRARY), laid, kit, lines)
        net.carried.update(made[0].carried)
        return len(not_drawn_findings(laid, net)), len(reference_findings(net))

    net = drawn_netlist(laid, kit, result.drawings, markers, LIBRARY)
    named = {page: {port_designation(laid, net.ids[k]): xy for k, xy in part.mating.items()} for page, part in net.pages.items()}
    page = next(p for p, mating in named.items() if "-U1-J2:2" in mating)
    here, there = named[page]["-U1-J2:2"], named[page]["-U1-J1:2"]
    drawing = result.drawings[page]
    moved = tuple(replace(s, x=there[0], y=there[1]) if (s.x, s.y) == here and dict(s.slots).get(MARKER_SLOT) else s for s in drawing.symbols)
    assert moved != drawing.symbols
    assert read(result.drawings) == (0, 0)
    assert read({**result.drawings, page: replace(drawing, symbols=moved)}) == (0, 1)
