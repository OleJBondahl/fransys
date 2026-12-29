"""A set's restriction names its cut nets and the nets it drops for want of a carrier (R520 B1)."""

import tempfile
from pathlib import Path
from typing import Any, NamedTuple

import fransys as fr
import pytest
from _factory import built, folded
from _model_build_cover import unit_document
from conventions_fixtures import house
from cross_unit_fixtures import cross_load, cross_src
from fransys_el import build_fitted, symbol_kit
from fransys_el.placement_env import make_env, pin_ref
from fransys_el.restrict import restriction
from fransys_el.scopes import DrawingScope, sym_units
from hypothesis import given
from hypothesis import strategies as st
from ring_cases import bank_model
from test_placement_sets_annexes import _built as _annexes_built
from test_placement_sets_annexes import _problem

from electrical_symbols import LIBRARY
from fransys_model import derive
from fransys_model.vocab.tables import functions


@folded
def _cached_problem() -> Any:
    return _problem()


@folded
def _cached_units() -> Any:
    return sym_units(*_annexes_built())


@given(data=st.data())
def test_a_scope_keeps_every_net_it_touches_cut_exactly_when_it_crosses_or_names_it_dropped(data: st.DataObject) -> None:
    """SG-EL C2 half 2: each net with a pin in the scope is kept or dropped, never both nor neither."""
    problem = _cached_problem()
    ids = [s.id for s in problem.symbols]
    drawn = data.draw(st.sets(st.sampled_from(ids), min_size=1))
    scope = DrawingScope(None, None, frozenset(ids if data.draw(st.booleans()) else drawn))
    inside = [(n, [p for p in n.pins if p.sym in scope.symbols]) for n in problem.nets]
    bare = data.draw(st.sets(st.sampled_from([p for _, ins in inside for p in ins])))
    result = restriction(problem, scope, bare, options=house().options, tags={}, units=_cached_units(), inner=())
    kept = {n.id: n for n in result.problem.nets}
    for net, ins in inside:
        crosses = len(ins) < len(net.pins)
        assert (net.id in kept) != (net.id in result.dropped) or not ins  # 1 kept xor dropped
        if net.id in kept:
            assert bool(kept[net.id].cut) == crosses  # 2 cut exactly when it crosses
        if net.id in result.dropped:
            assert crosses is True  # 3 a dropped net crosses, its inside pins all bare
            assert set(ins) <= bare
        if ins and crosses and set(ins) <= bare:
            assert net.id in result.dropped  # 5 the converse: a crossing net with every inside pin bare is dropped
    if scope.symbols == frozenset(ids):
        assert result.dropped == frozenset()  # 4 the whole scope cuts and drops nothing
        assert not any(n.cut for n in result.problem.nets)


_REL: dict[str, Any] = {"revision": 1, "interface_version": 1, "date": "2026-01-01", "text": "x", "by": "AB"}


class _Strip(NamedTuple):
    X1: Any


class _Lamp(NamedTuple):
    H1: Any


@fr.unit("demo-cut-inner", **_REL)
def _inner(u: Any) -> _Strip:
    strip = u.terminal_strip("X1", "DEMO-TB-2.5", interface=True)
    run = strip.run("SIG", 1)
    x2 = u.terminal_strip("X2", "DEMO-TB-2.5")
    x2.run("SPARE", 1)  # no wire reaches it: a spare terminal
    lamp = u.device("P1", "DEMO-LAMP-24")
    fr.series(lamp.lamp[1], x2.run("A", 1)[1].inner, wire=("WH", 0.75))
    fr.series(lamp.lamp[2], x2.run("0V", 1)[1].inner, wire=("WH", 0.75))
    return _Strip(run)


@fr.unit("demo-cut-outer", **_REL)
def _outer(u: Any) -> _Lamp:
    h2 = u.device("H1", "DEMO-LAMP-24")
    x7 = u.terminal_strip("X3", "DEMO-TB-2.5")
    inner = u.add(_inner, "U2")
    fr.series(h2.lamp[2], x7.run("0V", 1)[1].inner, wire=("WH", 0.75))
    fr.series(h2.lamp[1], inner.X1[1].outer, wire=("WH", 0.75))
    return _Lamp(h2)


@fr.unit("demo-cut-box", **_REL)
def _box(u: Any) -> _Strip:
    run = u.terminal_strip("X4", "DEMO-TB-2.5", interface=True).run("SIG", 1)
    lamp = u.device("P2", "DEMO-LAMP-24")
    x6 = u.terminal_strip("X6", "DEMO-TB-2.5")
    fr.series(lamp.lamp[1], x6.run("A", 1)[1].inner, wire=("WH", 0.75))
    fr.series(lamp.lamp[2], x6.run("0V", 1)[1].inner, wire=("WH", 0.75))
    return _Strip(run)


@pytest.mark.rule("WHERE-WIRED")
def test_a_terminal_a_cut_reaches_is_drawn_with_its_reference_and_a_spare_is_listed_only() -> None:
    """layout-0463: a nested unit's strip and a unit's boundary strip wired from outside are drawn in the unit's set; a spare is not."""
    root = Path(tempfile.mkdtemp())
    d = fr.design("demo_parts")
    c1 = d.location("C1", "Cabinet")
    d.add(_outer, "U1")
    box = d.add(_box, "U3", location=c1)
    outside = d.device("H9", "DEMO-LAMP-24", location=c1)
    ret = d.terminal_strip("X9", "DEMO-TB-2.5", location=c1)
    fr.series(outside.lamp[1], box.X1[1].outer, wire=("WH", 0.75))
    fr.series(outside.lamp[2], ret.run("0V", 1)[1].inner, wire=("WH", 0.75))
    docs = [unit_document(name) for name in ("demo-cut-outer", "demo-cut-inner", "demo-cut-box")]
    result = built(d, *docs)
    fr.write(result, root / "out", intermediates=root / "inter")
    codes = [f.code for f in result.findings]
    assert "CONNECTION_NOT_DRAWN" not in codes
    reached = {
        derive.item_designation(result.model, f.item): derive.function_is_reached(result.model, f.id) for f in functions(result.model).values()
    }
    spare = [r for k, r in reached.items() if "SPARE" in k]
    assert spare == [False]
    assert all(r for k, r in reached.items() if "SIG" in k)


def _wired_rail_ends(model: Any) -> list[tuple[Any, ...]]:
    """The ends of each boundary rail wire, the wires of one rail terminal merged, then the split power groups (public `derive` facts)."""
    by_terminal: dict[Any, set[Any]] = {}
    for wire in sorted(derive.boundary_rail_wires(model)):
        ends = derive.conductor_ends(model, wire)
        rail = [p for p in ends if derive.is_rail_terminal(model, derive.item_of_port(model, p))]
        by_terminal.setdefault(derive.port_function(model, rail[0]) if rail else wire, set()).update(ends)
    return [*(tuple(g) for g in by_terminal.values()), *derive.power_ends_split(model)]


def _groups(model: Any, env: Any) -> list[tuple[tuple[Any, ...], frozenset[Any]]]:
    """Each non-power group of ends the model owes, with the pins of the ones a symbol draws (read from `derive`, not `nets_of`)."""
    plain = [ph.ports for ph in derive.drawn_physical_nets(model) if derive.port_power_kind(model, ph.ports[0]).name == "NONE"]
    return [(g, frozenset(pin_ref(env, p) for p in g if p not in env.undrawn)) for g in [*plain, *_wired_rail_ends(model)]]


class _Rail(NamedTuple):
    terminals: tuple[fr.TerminalBlock, ...]


@fr.unit("demo-rail-box", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _rail_box(u: fr.Design) -> _Rail:
    u.location("C1", "Cabinet")
    psu = u.device("T1", "DEMO-PSU-24")
    lamp = u.device("P1", "DEMO-LAMP-24")
    x1 = u.terminal_strip("X1", "DEMO-TB-2.5-TWIN", interface=True)
    plus, minus = x1.run("24V", 2, bridged=True, rail=fr.L_PLUS), x1.run("GND", 2, bridged=True, rail=fr.M)
    dc = u.dc_supply("24V", plus=getattr(psu.output, "+"), minus=getattr(psu.output, "-"), voltage=24)
    fr.series(dc.plus.pin, plus[1].inner, wire=("RD", 0.75))
    fr.series(dc.minus.pin, minus[1].inner, wire=("BK", 0.75))
    fr.series(plus[1].inner, lamp.lamp[1], wire=("RD", 0.75))
    fr.series(minus[1].inner, lamp.lamp[2], wire=("BK", 0.75))
    return _Rail((plus[1], plus[2], minus[1], minus[2]))


def _rail_model() -> Any:
    """A unit whose boundary is a bridged 24V and GND rail run, wired from lamps outside: boundary rail wires exist."""
    d = fr.design("demo_parts", location="C1")
    d.location("C1", "Cabinet")
    io = d.add(_rail_box, "U1")
    lamps = (d.device("H1", "DEMO-LAMP-24"), d.device("H2", "DEMO-LAMP-24"))
    for pair, pole in ((io.terminals[:2], "1"), (io.terminals[2:], "2")):
        for terminal, lamp in zip(pair, lamps, strict=True):
            fr.series(terminal.outer, getattr(lamp.lamp, pole), wire=("RD", 0.75))
    return built(d, unit_document("demo-rail-box")).model


def _split_model() -> Any:
    """Two units' interface strips wired to each other: no drawing set holds both ends of a power wire, so `power_ends_split` is two groups."""
    d = fr.design("demo_parts", location="PLANT")
    plant = d.location("PLANT", "Plant room")
    one, two = d.add(cross_src, "U1", location=None), d.add(cross_load, "U2", location=None)
    for end in (1, 2):
        fr.series(one.strip[end].outer, two.strip[end].outer, wire=("RD", 0.5))
    model = built(d, unit_document("demo-cross-src"), unit_document("demo-cross-load"), unit_document(plant)).model
    assert len(derive.power_ends_split(model)) == 2  # the groups the third case is for
    return model


def _built(model: Any) -> tuple[Any, Any, Any, Any]:
    kit = symbol_kit(model, LIBRARY)
    kit, (problem, skipped), _ = build_fitted(model, kit, house(), LIBRARY)
    env = make_env(model, kit, house(), LIBRARY)
    return problem, skipped, env, _groups(model, env)


@pytest.fixture(scope="module")
def bank_build() -> tuple[Any, Any, Any, Any]:
    """One build of the 8-relay bank for the module (the 1 s shared-build rule)."""
    return _built(bank_model(8))


@pytest.fixture(scope="module")
def rail_build() -> tuple[Any, Any, Any, Any]:
    """One build of the boundary-rail unit for the module: the wired-rail groups the bank has none of."""
    return _built(_rail_model())


@pytest.fixture(scope="module")
def split_build() -> tuple[Any, Any, Any, Any]:
    """One build of the model whose power wires span sets: the split groups the other two have none of."""
    return _built(_split_model())


@pytest.mark.parametrize("which", ["bank_build", "rail_build", "split_build"])
def test_every_required_end_is_a_pin_of_one_net_or_named_by_a_skip(which: str, request: pytest.FixtureRequest) -> None:
    """SG-EL C2 half 1: a group of drawn ends is exactly one net, or a net skip names it; no pin is in two nets."""
    problem, skipped, env, groups = request.getfixturevalue(which)
    net_pins = [frozenset(n.pins) for n in problem.nets]
    assert sum(len(p) for p in net_pins) == len(frozenset().union(*net_pins))  # no pin in two nets
    assert sorted(map(sorted, (p for _, p in groups if len(p) >= 2))) == sorted(map(sorted, net_pins))
    owed = [g for g, p in groups if len(p) < 2 <= len(g) and not all(derive.port_function(env.model, x) in env.spare for x in g)]
    assert len([s for s in skipped if s.what == "net"]) == len(owed)
