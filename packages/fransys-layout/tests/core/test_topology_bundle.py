"""Tests for bundles in core/topology_split.py: a bundle is cut whole, never one member."""

from __future__ import annotations

import pytest

from fransys_layout.core import PinRef
from fransys_layout.core.flow_values import Attach, Cell, Column, Fan, Lane
from fransys_layout.core.topology_split import cut_nets, split_fans

NET_OF = {PinRef("M", "U"): "n1", PinRef("M", "V"): "n2", PinRef("M", "W"): "n3"}


def _box(sym: str, pin: str) -> Attach:
    return Attach(None, 0, 0, PinRef(sym, pin), net=NET_OF.get(PinRef(sym, pin), "n1"))


def _bundle(drivers: tuple[Attach, ...], legs: tuple[Attach, ...]) -> Fan:
    return Fan("f:b", ("n1", "n2", "n3"), drivers, legs, None, 3, "above")


def test_a_bundle_with_a_driver_and_a_leg_on_one_box_is_cut_whole() -> None:
    fan = _bundle((_box("M", "U"), _box("M", "W")), (_box("M", "V"), _box("P", "1")))
    cuts = cut_nets((), (fan,), NET_OF)
    assert cuts == {"n1", "n2", "n3"}
    assert split_fans((fan,), (), cuts)[0] == ()


def test_cutting_a_net_out_of_a_plain_fan_still_splits_it() -> None:
    fan = Fan("f:p", ("n1", "n2"), (_box("M", "U"),), (_box("P", "1"), _box("M", "V")), None, 1, "above")
    kept, links = split_fans([fan], [], {"n2"})
    assert [c.net for c in links] == ["n2"]
    assert kept[0].nets == ("n1",)


def test_an_attach_carries_its_net_and_cannot_be_built_without_one() -> None:
    assert Attach(None, 0, 0, PinRef("T", "n"), 0, net="n2").net == "n2"
    with pytest.raises(TypeError):
        Attach(None, 0, 0, PinRef("T", "n"))  # ty: ignore[missing-argument] - proves the net is required


def test_a_bundle_closing_a_ring_through_its_column_is_cut_whole() -> None:
    cells = (Cell("A", "R0", "1", "2"), Cell("B", "R0", "1", "2"))
    column = Column(id="c0", lanes=(Lane(cells=cells, offset=0),), heads=(), feet=(), height=2, width=1)
    drivers = (Attach("c0", 0, 1, PinRef("B", "2"), net="n1"), _box("X", "2"))
    legs = (Attach("c0", 0, 0, PinRef("A", "1"), net="n1"), Attach(None, 0, 0, PinRef("Y", "1"), net="n2"))
    fan = Fan("f:b", ("n1", "n2"), drivers, legs, None, 2, "above")
    cuts = cut_nets((column,), (fan,), {a.pin: a.net for a in (*drivers, *legs)})
    assert cuts == {"n1", "n2"}
    kept, links = split_fans((fan,), (), cuts)
    assert kept == ()
    assert [c.net for c in links] == ["n1", "n2"]
