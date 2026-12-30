"""Tests for core/topology_fans.py: attachments, fan ends, and the hub rule."""

from __future__ import annotations

from dataclasses import replace
from uuid import NAMESPACE_URL, uuid5

import pytest

from fransys_layout.core.errors import CoreError
from fransys_layout.core.flow_values import Cell
from fransys_layout.core.topology_elements import Elem, NetEnd
from fransys_layout.core.topology_fans import (
    Att,
    FanDraft,
    LaneDraft,
    attached_pin,
    classify,
    deal,
    resolve,
    turn_hubs,
)
from fransys_layout.core.topology_nets import FanEnv, fans_of
from fransys_layout.core.values import PinRef

from .flow_builders import elem, flow_of, free, net
from .topology_fixtures import box, read


def _lane(column: str, *syms: str) -> LaneDraft:
    return LaneDraft(column, 0, [Cell(s, "R0", "n", "s") for s in syms])


def _hub(name: str) -> Elem:
    return Elem(f"{name}#0", name, "free", "n", "s")


def _thr(key: str, *far: str) -> NetEnd:
    """A through end of element `key` with conductors to the "sym.pin" strings in `far`."""
    return NetEnd("t", key, PinRef(key[0], "n"), "through", frozenset(PinRef(*p.split(".")) for p in far))


def test_a_two_end_net_of_a_box_pin_and_a_lane_end_is_an_attachment() -> None:
    syms = [elem("a"), box("c"), elem("b"), elem("d")]
    r = read(syms, [net("x", "a.n", "c.s"), net("y", "b.s", "d.n"), net("z", "a.s", "b.n", "c.n")])
    assert attached_pin(r.ends_by_net["x"]) == PinRef("c", "s")
    assert attached_pin(r.ends_by_net["y"]) is None
    assert attached_pin(r.ends_by_net["z"]) is None


def test_a_box_pin_and_a_through_end_is_an_attachment_but_two_throughs_are_not() -> None:
    """RL-W2 PORT-LINE: a terminal wired to a card pin stands on that pin."""
    r = read([box("c"), free("h2"), free("h3")], [net("x", "c.s", "h2.n", "h2.s")])
    assert attached_pin(r.ends_by_net["x"]) == PinRef("c", "s")
    r = read([box("c"), free("h2"), free("h3")], [net("x", "c.s", "h2.n", "h2.s", "h3.n", "h3.s")])
    assert attached_pin(r.ends_by_net["x"]) is None


def test_drivers_are_foot_ends_and_south_box_pins_and_legs_are_head_ends_and_north_ones() -> None:
    syms = [elem("a"), elem("b"), elem("c"), box("p"), box("q")]
    r = read(syms, [net("t", "a.s", "b.n", "c.n", "p.s", "q.n")])
    la, lb, lc = _lane("A", "a"), _lane("B", "b"), _lane("C", "c")
    slot = {("a@s", "s"): (la, "foot"), ("b@n", "n"): (lb, "head"), ("c@n", "n"): (lc, "head")}
    drivers, legs, throughs, cross = classify(r.ends_by_net["t"], slot, r.syms, "S")
    assert drivers == [Att(la, "foot"), Att(None, "boxpin", PinRef("p", "s"))]
    assert legs == [Att(lb, "head"), Att(lc, "head"), Att(None, "boxpin", PinRef("q", "n"))]
    assert (throughs, cross) == ([], False)


def test_an_end_off_a_lane_end_is_a_cross_link_and_a_hub_is_a_through() -> None:
    r = read([elem("a"), elem("b"), elem("c")], [net("t", "a.s", "b.s", "c.n")])
    slot = {("a@s", "s"): (_lane("A", "a"), "foot")}
    _, _, throughs, cross = classify(r.ends_by_net["t"], slot, r.syms, "S")
    assert cross
    assert throughs == []
    r = read([elem("a"), free("h2")], [net("t", "a.s", "h2.n", "h2.s")])
    assert classify(r.ends_by_net["t"], {}, r.syms, "S")[2] == ["h2#0"]


def test_hub_with_no_driver_heads_the_first_leg_and_others_stay() -> None:
    l1, l2 = _lane("L1", "x"), _lane("L2", "y")
    fan = FanDraft("f", ["t"], [], [Att(l1, "head"), Att(l2, "head")])
    new = deal(fan, [_thr("g#0", "q.s"), _thr("h#0", "x.n", "y.n")], {"g#0": _hub("g"), "h#0": _hub("h")}, "c:")  # g: first, no hub (PUMP-ALIGN)
    assert [c.sym for c in l1.cells] == ["h", "x"]
    assert [c.sym for c in l2.cells] == ["y"]
    assert (fan.hub, [lane.column for lane in new]) == ("h", ["c:g"])
    assert fan.drivers == [Att(l1, "hub-head")]
    assert fan.legs == [Att(l1, "after-hub"), Att(l2, "head"), Att(new[0], "head")]


def test_hub_with_no_leg_foots_the_first_driver() -> None:
    d = _lane("D", "x")
    fan = FanDraft("f", ["t"], [Att(d, "foot")], [])
    deal(fan, [_thr("h#0")], {"h#0": _hub("h")}, "c:")
    assert [c.sym for c in d.cells] == ["x", "h"]
    assert fan.hub == "h"
    assert fan.drivers == [Att(d, "before-hub")]
    assert fan.legs == [Att(d, "hub-foot")]


def test_hub_with_no_leg_foots_the_driver_it_has_a_conductor_to() -> None:
    d1, d2 = _lane("D1", "x"), _lane("D2", "w")
    fan = FanDraft("f", ["t"], [Att(d1, "foot"), Att(d2, "foot")], [])
    deal(fan, [_thr("h#0", "w.s")], {"h#0": _hub("h")}, "c:")
    assert ([c.sym for c in d1.cells], [c.sym for c in d2.cells]) == (["x"], ["w", "h"])
    assert fan.drivers == [Att(d1, "foot"), Att(d2, "before-hub")]


def test_a_through_stands_over_a_leg_it_has_conductors_to_and_the_rest_take_lanes_of_their_own() -> None:
    d, l1, l2 = _lane("D", "x"), _lane("L1", "y"), _lane("L2", "z")
    fan = FanDraft("f", ["t"], [Att(d, "foot")], [Att(l1, "head"), Att(l2, "head")])
    elems = {f"{n}#0": _hub(n) for n in ("h10", "h2", "h3")}
    new = deal(fan, [_thr("h10#0", "y.n", "x.s"), _thr("h2#0", "x.s"), _thr("h3#0", "x.s")], elems, "c:")
    assert [c.sym for c in l1.cells] == ["h10", "y"]
    assert [c.sym for c in l2.cells] == ["z"]  # h2 has no conductor to z.n
    assert [lane.column for lane in new] == ["c:h2", "c:h3"]
    assert fan.legs[-1] == Att(new[-1], "head")
    assert fan.hub is None


def test_a_through_with_one_conductor_to_a_leg_head_stands_over_the_trunk_of_any_fan() -> None:
    l1, l2 = _lane("L1", "y"), _lane("L2", "z")
    fan = FanDraft("f", ["t"], [], [Att(l1, "head"), Att(l2, "head")])
    new = deal(fan, [_thr("g#0", "z.n"), _thr("h#0", "y.n")], {"g#0": _hub("g"), "h#0": _hub("h")}, "c:")
    assert [c.sym for c in l1.cells] == ["h", "y"]
    assert not new
    assert Att(l1, "hub-head") in fan.drivers  # the fan hangs from it, as from a hub at a head
    l3 = _lane("L3", "y")
    driven = FanDraft("f", ["t"], [Att(_lane("D", "x"), "foot")], [Att(l3, "head"), Att(_lane("L4", "z"), "head")])
    assert not deal(driven, [_thr("h#0", "y.n")], {"h#0": _hub("h")}, "c:")
    assert [c.sym for c in l3.cells] == ["h", "y"]  # a driven fan too (w08)


def test_resolve_gives_final_indexes_and_pins_after_a_hub_is_dealt() -> None:
    l1 = _lane("L1", "x")
    fan = FanDraft("f", ["t"], [], [Att(l1, "head")])
    deal(fan, [_thr("h#0", "x.n")], {"h#0": _hub("h")}, "c:")
    fan.drivers = [replace(a, net="t") for a in fan.drivers]
    fan.legs = [replace(a, net="t") for a in fan.legs]
    assert resolve(fan.drivers[0]).cell == 0
    assert resolve(fan.drivers[0]).pin == PinRef("h", "s")
    assert resolve(fan.legs[0]).cell == 1
    assert resolve(fan.legs[0]).pin == PinRef("x", "n")


def test_resolve_refuses_an_attachment_with_no_net() -> None:
    with pytest.raises(CoreError, match="no net"):
        resolve(Att(_lane("L1", "x"), "head"))


def test_resolve_refuses_an_attachment_on_a_cell_with_no_pin_on_that_side() -> None:
    lane = LaneDraft("L1", 0, [Cell("x", "R180", "n", None)])
    with pytest.raises(CoreError, match="x has no pin on its foot side"):
        resolve(Att(lane, "foot", net="t"))


def test_a_hub_at_a_lanes_foot_turns_to_stand_with_its_net_pin_toward_the_lane() -> None:
    d = _lane("D", "x")
    fan = FanDraft("f", ["t"], [Att(d, "foot")], [])
    deal(fan, [_thr("h#0")], {"h#0": _hub("h")}, "c:")
    turn_hubs(fan, {"h": "s"}, "R180")
    hub = d.cells[1]
    assert (hub.sym, hub.orient, hub.top_pin) == ("h", "R180", "s")


@pytest.mark.parametrize(("drivers", "far", "pin"), [("y", ("x.n", "y.s"), "s"), ("", ("x.n",), "n")], ids=["leg head", "head hub"])
def test_a_hub_over_a_leg_turns_to_meet_the_fan_with_its_facing_pin(drivers: str, far: tuple[str, ...], pin: str) -> None:
    """R924, R7397: a leg's head has the facing pin on top, a head hub at its foot."""
    leg = _lane("L", "x")
    fan = FanDraft("f", ["t"], [Att(_lane("D", sym), "foot") for sym in drivers], [Att(leg, "head")])
    deal(fan, [_thr("h#0", *far)], {"h#0": _hub("h")}, "c:")
    turn_hubs(fan, {"h": pin}, "R180", {PinRef("h", "n" if pin == "s" else "s")})
    assert (leg.cells[0].orient, leg.cells[0].top_pin) == ("R180", "s")


def test_a_through_end_of_a_net_that_becomes_a_cross_link_is_dealt_a_cell_and_the_link_keeps_it() -> None:
    """layout-0486: a net role places a symbol, it never withholds one; the terminal wired on one side stands on that pin."""
    r = read([elem("a"), elem("b"), free("h2")], [net("t", "a.s", "b.s", "h2.n")])
    env = FanEnv({}, [], r.elems, r.syms, {}, flip_turn="R180", drive="S")
    _, links, _, _ = fans_of(r.ends_by_net, {}, env)
    assert [(k[0].split("#")[0], k[1]) for k in env.slot] == [("h2", "n")]
    assert len(env.lanes) == 1
    assert {a.pin.sym for a in links[0].ends} == {"a", "b", "h2"}


def test_an_element_wired_to_a_cross_net_by_one_pin_and_a_fan_by_the_other_is_dealt_once() -> None:
    """One slot key (the n pin) for a dealt through element, whichever pin the first net to deal it uses."""
    syms = [elem("a"), elem("b"), free("h"), elem("src"), elem("l1"), elem("l2")]
    r = read(syms, [net("x", "a.s", "b.s", "h.s"), net("y", "src.s", "h.n", "l1.n", "l2.n")])
    slot = {("src@s", "s"): (_lane("S", "src"), "foot"), ("l1@n", "n"): (_lane("L1", "l1"), "head"), ("l2@n", "n"): (_lane("L2", "l2"), "head")}
    env = FanEnv(slot, [], r.elems, r.syms, {}, flip_turn="R180", drive="S")
    fans, links, _, _ = fans_of(r.ends_by_net, {}, env)
    lanes = {id(lane): lane for lane in (*env.lanes, *(v[0] for v in slot.values()))}
    standing = [c.sym for lane in lanes.values() for c in lane.cells]
    assert (len(links), len(fans), standing.count("h")) == (1, 1, 1)


def test_a_turned_hub_stands_once_for_its_net_on_the_other_pin() -> None:
    r = read([elem("l1"), elem("l2"), free("h")], [net("t", "l1.n", "h.s"), net("u", "l2.n", "h.n")])
    slot = {("l1@n", "n"): (_lane("L1", "l1"), "head"), ("l2@n", "n"): (_lane("L2", "l2"), "head")}
    env = FanEnv(slot, [], r.elems, r.syms, {}, flip_turn="R180", drive="S", wired={PinRef("h", "n"), PinRef("h", "s")})
    fans_of(r.ends_by_net, {}, env)
    lanes = {id(lane): lane for lane in (*env.lanes, *(v[0] for v in slot.values()))}
    assert [c.orient for lane in lanes.values() for c in lane.cells if c.sym == "h"] == ["R180"]


def test_a_head_hub_with_no_conductor_on_its_other_pin_does_not_turn() -> None:
    leg = _lane("L", "x")
    fan = FanDraft("f", ["t"], [], [Att(leg, "head")])
    deal(fan, [_thr("h#0", "x.n")], {"h#0": _hub("h")}, "c:")
    turn_hubs(fan, {"h": "n"}, "R180")
    assert leg.cells[0].orient == "R0"


def test_a_standing_through_element_hangs_as_a_leg_from_a_net_that_uses_its_top_pin() -> None:
    """SPLICE-LEG-ONE-ID: net x stands h by its bottom pin; net y meets h at the top pin of that lane, so y's fan hangs h below its trunk."""
    syms = [elem("a"), elem("b"), free("h"), elem("src"), elem("l1"), elem("l2")]
    r = read(syms, [net("x", "a.s", "b.s", "h.s"), net("y", "src.s", "h.n", "l1.n", "l2.n")])
    slot = {("src@s", "s"): (_lane("S", "src"), "foot"), ("l1@n", "n"): (_lane("L1", "l1"), "head"), ("l2@n", "n"): (_lane("L2", "l2"), "head")}
    env = FanEnv(slot, [], r.elems, r.syms, {}, flip_turn="R180", drive="S")
    (fan,), _, _, _ = fans_of(r.ends_by_net, {}, env)
    assert [a.column for a in fan.legs] == ["S", "L2", "c:h"]  # the first leg stands under the driver
    assert [a.column for a in fan.drivers] == ["S"]


def _salted_fans(salt: str) -> str:
    """Three fans (hubs and legs) under `salt`: symbol ids are designation + hex, net ids hex, as in a build; the flow with each id read back."""
    names = [*(f"S{i}" for i in range(3)), *(f"C{i}" for i in range(6)), *(f"H{i}" for i in range(3)), *(f"N{i}" for i in range(3))]
    ids = {n: uuid5(NAMESPACE_URL, f"salt-{salt}{n}").hex for n in names}
    ids = {n: h if n[0] == "N" else f"{n}@{h}" for n, h in ids.items()}
    syms = [*(elem(ids[n]) for n in names if n[0] in "SC"), *(free(ids[n]) for n in names if n[0] == "H")]
    nets = [
        net(ids["N0"], f"{ids['S0']}.s", f"{ids['H0']}.n", f"{ids['C0']}.n", f"{ids['C1']}.n"),
        net(ids["N1"], f"{ids['S1']}.s", f"{ids['H1']}.n", f"{ids['H2']}.n", f"{ids['C3']}.n", f"{ids['C4']}.n"),
        net(ids["N2"], f"{ids['S2']}.s", f"{ids['C5']}.n", f"{ids['C2']}.n"),
    ]
    out = repr(flow_of(syms, nets))
    for name, one in ids.items():
        out = out.replace(one, name)
    return out


@pytest.mark.rule("BUNDLE")
@pytest.mark.parametrize("id_set", ["a", "b", "c", "d", "e"])  # not named `salt`: that name marks a test salted, left out of `just ci`
def test_a_fan_deals_the_same_lanes_at_every_id_salt(id_set: str) -> None:
    """NUMBER-SORT, layout-0465: nets, hubs and legs are dealt in the order given, so a salt moves no lane."""
    assert _salted_fans(id_set) == _salted_fans("-")


@pytest.mark.parametrize(("far", "links"), [(("c.s", "d.n"), 1), (("c.s",), 0)], ids=["between", "stub"])
def test_a_through_between_two_box_pins_hangs_under_one_and_is_wired_to_the_other_else_it_is_a_leaf(far: tuple[str, ...], links: int) -> None:
    """R6506: no leg lane to stand on, yet the wire runs through it."""
    r = read([box("c"), box("d"), free("h")], [net("x", "c.s", "d.n", "h.n", "h.s")])
    (through,) = [e for e in r.ends_by_net["x"] if e.site == "through"]
    ends = (*(e for e in r.ends_by_net["x"] if e.site != "through"), replace(through, far=frozenset(PinRef(*p.split(".")) for p in far)))
    fans, cross, attached, _ = fans_of({"x": ends}, {}, FanEnv({}, [], r.elems, r.syms, {}, flip_turn="R180", drive="S"))
    assert (len(cross), len(fans), list(attached.values())) == (links, 1 - links, [PinRef("c", "s")] * links)
    assert [{(a.pin.sym, a.pin.pin) for a in k.ends} for k in cross] == [{("h", "s"), ("d", "n")}] * links
