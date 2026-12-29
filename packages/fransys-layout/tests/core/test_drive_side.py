"""The card edges are `Options.card_edges` (R5983): a box pin on the foot edge drives its net (R2761)."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from fransys_layout.core import topology_boxchain, topology_fans
from fransys_layout.core.values import PinRef, Side

_SYMS: Any = {"A": SimpleNamespace(pins=[SimpleNamespace(id="1", side="N"), SimpleNamespace(id="2", side="S")])}
_PINS = [PinRef("A", "1"), PinRef("A", "2")]


@pytest.mark.parametrize(("drive", "driving"), [("S", {PinRef("A", "2")}), ("N", {PinRef("A", "1")})])
def test_the_driving_pins_are_on_the_foot_edge(drive: Side, driving: set[PinRef]) -> None:
    assert topology_fans._driving(_PINS, _SYMS, drive) == driving


@pytest.mark.parametrize(("edges", "facing"), [(("N", "S"), True), (("S", "N"), False)])
def test_hops_face_by_the_card_edges(edges: tuple[Side, Side], *, facing: bool) -> None:
    drawn: Any = {
        "a": SimpleNamespace(id="a", pins=[SimpleNamespace(id="1", side="S")]),
        "b": SimpleNamespace(id="b", pins=[SimpleNamespace(id="1", side="N")]),
    }
    ends: Any = {"n": [SimpleNamespace(pin=PinRef("a", "1")), SimpleNamespace(pin=PinRef("b", "1"))]}
    hops: Any = {("a", "b"): ["n"]}
    assert topology_boxchain._facing(("a", "b"), hops, ends, drawn, edges) is facing
