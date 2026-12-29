"""A net a drawing set cuts keeps its in-set pins and names them in `cut` (UNIT-SCOPE, CUT-ENDS)."""

from dataclasses import replace
from typing import NamedTuple

import fransys as fr
import pytest
from _factory import built
from _model_build_cover import unit_document
from conventions_fixtures import house
from fransys.colours import BU
from fransys_el import build_fitted, symbol_kit
from fransys_el.lay_out_core import set_problems
from fransys_el.restrict import _carried, _carriers, restriction
from fransys_el.scopes import DrawingScope, drawing_scopes, frame_titles

from electrical_symbols import LIBRARY
from fransys_layout.core import Facts, PinRef, Unit


def _problem():
    d = fr.design("demo_parts", location="CAB")
    first, second = d.device("K1", "DEMO-RLY-2CO-24"), d.device("K2", "DEMO-RLY-2CO-24")
    third = d.device("K3", "DEMO-RLY-2CO-24")
    fr.series(first.coil.A2, second.coil.A1, wire=(BU, 0.5))
    fr.series(first.coil.A2, third.coil.A1, wire=(BU, 0.5))
    zero = d.terminal_strip("X1", "DEMO-TB-2.5", 3, bridged=True, rail=fr.M)
    rail = d.terminal_strip("X24", "DEMO-TB-2.5", 1)
    d.dc_supply("PS1", plus=rail[1], minus=zero[1], voltage=24)
    fr.series(first.coil.A1, zero[1].outer, wire=(BU, 0.5))
    fr.series(second.coil.A2, zero[2].outer, wire=(BU, 0.5))
    fr.series(third.coil.A2, zero[3].outer, wire=(BU, 0.5))
    model = built(d).model
    return build_fitted(model, symbol_kit(model, LIBRARY), house(), LIBRARY)[1][0]


def _root(problem):
    """`restriction`'s units of a model with no unit: every symbol in the root."""
    return dict.fromkeys((s.id for s in problem.symbols), "")


def _shared(problem):
    return max(problem.nets, key=lambda n: len({p.sym for p in n.pins}))


def _scoped(problem, ids):
    return restriction(problem, DrawingScope(None, None, frozenset(ids)), options=house().options, tags={}, units=_root(problem), inner=()).problem


def test_a_net_cut_to_two_symbols_one_symbol_or_none_keeps_its_in_set_pins_and_marks_them_cut() -> None:
    problem = _problem()
    net = _shared(problem)
    syms = sorted({p.sym for p in net.pins})
    assert len(syms) == 3
    (kept,) = (n for n in _scoped(problem, syms[:2]).nets if n.id == net.id)
    assert {p.sym for p in kept.pins} == set(syms[:2])
    assert [c.pin for c in kept.cut] == list(kept.pins[:1])
    scoped = _scoped(problem, [syms[0]])
    (kept,) = (n for n in scoped.nets if n.id == net.id)
    assert kept.pins == tuple(c.pin for c in kept.cut)
    assert {p.sym for p in kept.pins} == {syms[0]}
    assert [s.id for s in scoped.symbols] == [syms[0]]
    whole = _scoped(problem, sorted(s.id for s in problem.symbols))
    assert all(n.cut == () for n in whole.nets)
    assert net in whole.nets


def test_a_net_cut_with_three_in_set_pins_names_one_carrier_the_first() -> None:
    pins = tuple(PinRef(sym, "1") for sym in ("K1", "K2", "K3"))
    assert _carriers(pins, (), ()) == (PinRef("K1", "1"),)


@pytest.mark.rule("VIEW")
@pytest.mark.parametrize(
    "boundary",
    [pytest.param("K2", marks=pytest.mark.rule("UNIT-CUT-CARRIERS"), id="UNIT-CUT-CARRIERS"), "K3"],
)
def test_a_unit_boundary_pin_is_the_carrier_before_a_lower_pin(boundary) -> None:
    pins = tuple(PinRef(sym, "1") for sym in ("K1", "K2", "K3"))
    assert _carriers(pins, [PinRef(boundary, "1")], ()) == (PinRef(boundary, "1"),)


def test_a_pin_no_conductor_leaves_is_never_the_carrier() -> None:
    pins = tuple(PinRef(sym, "1") for sym in ("K1", "K2"))
    assert _carriers(pins, (), [PinRef("K1", "1")]) == (PinRef("K2", "1"),)
    assert _carriers(pins, (), pins) == ()


def test_a_scopes_frames_reach_the_restricted_problems_hints_whole_or_cut() -> None:
    problem = _problem()
    cut = sorted({p.sym for p in _shared(problem).pins})[:2]
    frames = (("unit:u", frozenset(cut[:1])),)
    for ids in ([s.id for s in problem.symbols], cut):
        assert (
            restriction(
                problem, DrawingScope(None, None, frozenset(ids), frames=frames), options=house().options, tags={}, units=_root(problem), inner=()
            ).problem.hints.frames
            == frames
        )


def test_an_own_edge_boundary_pin_with_an_in_unit_wire_keeps_its_far_end_in_another_unit() -> None:
    """el-0108: the wire inside the unit does not carry the conductor that leaves it, so the cut still sees the far end and stubs the pin."""
    x, k, h = PinRef("X", "in"), PinRef("K", "in"), PinRef("H", "in")
    facts = Facts(units=(Unit("u", None, (x,)),), far_ends=((x, k), (x, h)))
    kept = _carried(facts, DrawingScope(None, None, frozenset({"X", "K"})), frozenset({"H"}), ((), {}), {}).far_ends
    assert kept == ((x, k), (x, h))


class _Open(NamedTuple):
    pass


@fr.unit("demo-ext", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _ext(u):
    k1 = u.device("K1", "DEMO-RLY-2CO-24")
    x90 = u.terminal_strip("X90", None, 3, external=True)
    fr.series(x90[1].outer, k1.coil.A1, wire=("WH", 0.5))
    zero = u.terminal_strip("X91", "DEMO-TB-2.5", 1, rail=fr.M)
    rail = u.terminal_strip("X92", "DEMO-TB-2.5", 1)
    u.dc_supply("PS1", plus=rail[1], minus=zero[1], voltage=24)
    fr.series(k1.coil.A2, zero[1].outer, wire=("BU", 0.5))
    return _Open()


def test_an_external_root_is_framed_by_others_in_each_set_with_no_unit_above_it() -> None:
    d = fr.design("demo_parts")
    cab = d.location("CAB", "Cabinet")
    d.add(_ext, "U1", location=cab)
    model = built(d).model
    kit = symbol_kit(model, LIBRARY)
    titles = frame_titles(model, kit)
    by_others = {k for k, (es, text) in titles.items() if es == "unit-outline-by-others" and text == ""}
    assert len(by_others) == 1
    framed = [dict(s.frames) for s in drawing_scopes(model, kit) if s.frames]
    assert framed
    assert all(set(f) <= set(titles) for f in framed)
    assert any(len(f[k]) == 3 for f in framed for k in by_others if k in f)


def test_a_copy_pin_whose_only_conductor_stays_in_its_own_unit_carries_no_cut_net() -> None:
    """MATE-DANGLING: a lone stub there names no far pin, so the net's piece in the set is dropped, not drawn as a bare lead."""
    problem = _problem()
    net = _shared(problem)
    lone, *rest = sorted({p.sym for p in net.pins})
    pin = next(p for p in net.pins if p.sym == lone)
    far = next(p for p in net.pins if p.sym == rest[0])
    inner = replace(problem, facts=replace(problem.facts, far_ends=((pin, far),)))
    scope = DrawingScope(None, None, frozenset({lone}), copies=frozenset({lone}))
    scoped = restriction(inner, scope, options=house().options, tags={}, units=dict.fromkeys(_root(problem), "v"), inner={pin, far}).problem
    assert [n for n in scoped.nets if n.id == net.id] == []


@pytest.mark.rule("CONDUCTOR-INK")
def test_a_piece_of_one_pin_in_a_joined_net_stays_a_net_of_its_own() -> None:
    problem = _problem()
    net = _shared(problem)
    k1, k2, k3 = sorted({p.sym for p in net.pins})
    own, other = DrawingScope(None, None, frozenset({k1, k2})), DrawingScope(None, None, frozenset({k2, k3}))
    pieces = {net.pins[0]: "alone"}
    nets = restriction(
        problem, own, scopes=(own, other), options=house().options, tags={}, units=_root(problem), pieces=pieces, inner=()
    ).problem.nets
    split = {n.id: n for n in nets if set(n.pins) <= set(net.pins)}
    assert sorted(p for n in split.values() for p in n.pins) == sorted(p for p in net.pins if p.sym in own.symbols)
    assert (split["alone"].pins, split["alone"].cut) == ((net.pins[0],), ())


class _Io(NamedTuple):
    x1: fr.TerminalStrip


@fr.unit("demo-rail-in", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")
def _inner(u: fr.Design) -> _Io:
    fr.series(u.device("H1", "DEMO-LAMP-24").lamp[1], u.device("H2", "DEMO-LAMP-24").lamp[2], wire=(BU, 0.5))
    return _Io(u.terminal_strip("X1", "DEMO-TB-2.5", 1, rail=fr.M, interface=(1,)))


@fr.unit("demo-rail-cab", revision=1, interface_version=1, date="2026-02-02", text="First", by="XX")
def _cab(u: fr.Design) -> _Io:
    inner = u.add(_inner, "A1")
    fr.series(u.device("H3", "DEMO-LAMP-24").lamp[1], inner.x1[1].outer, wire=(BU, 0.5))
    return inner


def test_a_boundary_rail_terminal_is_never_drawn_in_its_own_units_set() -> None:
    d = fr.design("demo_parts", location="CAB")
    model = built(d, unit_document(d.add(_cab, "C1"))).model
    kit = symbol_kit(model, LIBRARY)
    problem = build_fitted(model, kit, house(), LIBRARY)[1][0]
    sets = [cuts.problem.symbols for _, cuts, _ in set_problems(model, kit, problem, (house(), LIBRARY))]
    assert any("A1/X1/" in s.id for s in problem.symbols)
    (inner,) = (syms for syms in sets if any("A1/H1/" in s.id for s in syms))
    assert not any("A1/X1/" in s.id for s in inner)
