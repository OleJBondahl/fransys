"""Tests for core/topology_elements.py: elements of a symbol and the roles of a net's ends."""

from __future__ import annotations

from dataclasses import replace

import pytest
from turn_fixtures import refit

from fransys_layout import core
from fransys_layout.core.order import sym_ranks
from fransys_layout.core.topology_elements import NetEnd, elements, net_ends, netted_pins
from fransys_layout.core.values import BoxSpec, CutEnd, Net, Pin, PinRef
lazy from fransys_layout.core.sym_values import Sym

from .blocks_fixtures import ranked
from .flow_builders import OPTIONS, elem, free, net, poles, problem


def _ends(syms: list[Sym], nets: list[Net], net_id: str, out: tuple[str, ...] = ()) -> tuple[NetEnd, ...]:
    """The ends of one net, with elements read from the symbols as stage 1 reads them."""
    prob = problem(ranked(syms), nets)
    wired = netted_pins(prob)
    elem_of_pin = {PinRef(sym.id, pin): e for sym in prob.symbols for e in elements(sym, wired) for pin in (e.n_pin, e.s_pin) if pin is not None}
    by_id = {sym.id: sym for sym in prob.symbols}
    found = next(n for n in prob.nets if n.id == net_id)
    far = {PinRef(*ref.split(".")): frozenset({PinRef("z", "n")}) for ref in out}
    return net_ends(found, elem_of_pin, by_id, far, sym_ranks(prob))


def test_poles_with_equal_pin_dx_become_one_element_per_pole() -> None:
    m = poles("m", 3)
    wired = {PinRef(m.id, p.id): "x" for p in m.pins}
    pairs = [(e.form, e.n_pin, e.s_pin) for e in elements(m, wired)]
    assert pairs == [("pole", "n0", "s0"), ("pole", "n1", "s1"), ("pole", "n2", "s2")]


def test_free_sided_symbol_gets_one_element_for_its_one_node() -> None:
    h = free("h")
    wired = {PinRef(h.id, p.id): "bus" for p in h.pins}
    (only,) = elements(h, wired)
    assert (only.form, only.n_pin, only.s_pin) == ("free", "n", "s")


def test_a_single_is_one_element() -> None:
    a = elem("a", stand_s="GROUND")
    (only,) = elements(a, {})
    assert (only.form, only.n_pin, only.s_pin) == ("single", None, "s")


@pytest.mark.rule("NET-END-THROUGH")
def test_net_end_roles_top_bottom_side_through_and_boxpin() -> None:
    top = _ends([elem("a"), elem("b")], [net("x", "a.n", "b.n"), net("y", "a.s", "b.s")], "x")
    bottom = _ends([elem("a"), elem("b")], [net("x", "a.n", "b.n"), net("y", "a.s", "b.s")], "y")
    both = _ends([elem("a"), elem("b")], [net("x", "a.n", "a.s", "b.n")], "x")
    through = _ends([free("t")], [net("x", "t.n", "t.s")], "x")
    side_pin = replace(elem("a"), pins=(Pin("e", "E", 8, 0, 0),), nodes=(("e",),))
    side = _ends([side_pin, elem("b")], [net("x", "a.e", "b.n")], "x")
    box = replace(elem("c"), box=BoxSpec(("n", "s"), 16, {"n": 16, "s": 16}))
    boxed = _ends([elem("a"), box], [net("x", "c.s", "a.n")], "x")
    assert [e.site for e in top] == ["top", "top"]
    assert [e.site for e in bottom] == ["bottom", "bottom"]
    assert [e.site for e in both] == ["top", "bottom", "top"]  # R1574: a pole keeps one end per pin
    assert [e.site for e in through] == ["through"]  # a terminal's two pins fold to one end
    assert [e.site for e in side] == ["side", "top"]
    assert [e.site for e in boxed] == ["top", "boxpin"]


def test_a_free_end_whose_net_continues_outside_the_set_is_not_a_through_end() -> None:
    """A lone free-form terminal is a through end; with its pin in `net.cut` it ends at the pin."""
    whole = net("x", "t.n")
    cut = replace(whole, cut=(CutEnd(PinRef("t", "n")),))
    assert [e.site for e in _ends([free("t")], [whole], "x")] == ["through"]
    assert [e.site for e in _ends([free("t")], [cut], "x")] == ["top"]


def test_net_ends_come_back_in_rank_order_whatever_the_input_order() -> None:
    forward = _ends([elem("h1"), elem("h2"), replace(elem("h10"), rank=-1)], [net("x", "h1.s", "h2.s", "h10.s")], "x")
    reverse = _ends([replace(elem("h10"), rank=-1), elem("h2"), elem("h1")], [net("x", "h2.s", "h10.s", "h1.s")], "x")
    assert [e.pin.sym for e in forward] == ["h10", "h1", "h2"]
    assert forward == reverse


def test_elements_come_back_in_natural_key_order_whatever_the_pin_order() -> None:
    u = replace(
        elem("u"),
        pins=(Pin("p10", "S", 16, 16, 1, 1), Pin("p2", "S", 0, 16, 0, 1)),
        nodes=(("p2",), ("p10",)),
    )
    forward = elements(u, {})
    reverse = elements(refit(u, pins=tuple(reversed(u.pins))), {})
    assert [e.key for e in forward] == ["u@p2", "u@p10"]
    assert forward == reverse


def test_solve_carries_the_wired_pins_and_the_surface_does_not_export_the_function() -> None:
    prob = problem([elem("a"), elem("b")], [net("x", "a.n", "b.n")])
    assert "netted_pins" not in core.__all__
    assert dict(core.solve(prob, OPTIONS).wired) == {(1, PinRef("a", "n")): "x", (1, PinRef("b", "n")): "x"}


def test_a_terminal_with_both_pins_on_the_net_ends_at_the_pin_whose_conductor_reaches_another_symbol() -> None:
    """R5571: name order (n) stays where both pins or none reach another symbol."""
    syms, nets = [free("t"), elem("a"), elem("b")], [net("x", "t.n", "t.s", "a.n", "b.n")]
    prob = problem(syms, nets)
    wired = netted_pins(prob)
    elem_of_pin = {PinRef(s.id, p): e for s in prob.symbols for e in elements(s, wired) for p in (e.n_pin, e.s_pin) if p}
    by_id = {s.id: s for s in prob.symbols}

    def pick(far: dict[PinRef, frozenset[PinRef]]) -> PinRef:
        return next(e.pin for e in net_ends(prob.nets[0], elem_of_pin, by_id, far, sym_ranks(prob)) if e.site == "through")

    t_n, t_s, a_n = PinRef("t", "n"), PinRef("t", "s"), PinRef("a", "n")
    assert pick({t_s: frozenset({a_n})}) == t_s
    assert pick({t_n: frozenset({a_n})}) == t_n
    assert pick({t_n: frozenset({a_n}), t_s: frozenset({a_n})}) == t_n
    assert pick({t_s: frozenset({t_n})}) == t_n


def test_a_net_of_two_folded_ends_is_a_series_the_earlier_above_and_turned_to_its_cable() -> None:
    """R7280 addition 1, R7400: no pin whose conductor leaves the set is taken; three ends, or a cut net, stay through ends."""
    syms, two = [free("t"), free("u")], net("x", "t.n", "t.s", "u.n", "u.s")
    three = net("x", "t.n", "t.s", "u.n", "u.s", "v.n", "v.s")
    cut = replace(two, cut=(CutEnd(PinRef("t", "n")),))
    for out, pin in (((), "s"), (("t.s",), "n")):
        assert [(e.site, e.pin) for e in _ends(syms, [two], "x", out)] == [("bottom", PinRef("t", pin)), ("top", PinRef("u", "n"))]
    for found in (
        _ends([*syms, free("v")], [three], "x"),
        _ends(syms, [cut], "x"),
        _ends(syms, [two], "x", ("t.s", "t.n")),
        _ends(syms, [two], "x", ("u.n",)),
    ):
        assert {e.site for e in found} == {"through"}
