"""The one frame fact "a box pin on the S side drives, y grows down" (R2761): the sites read `sides.DRIVE_SIDE`."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from fransys_layout.core import sides, topology_boxchain, topology_fans
from fransys_layout.core.values import PinRef

_SYMS: Any = {"A": SimpleNamespace(pins=[SimpleNamespace(id="1", side="N"), SimpleNamespace(id="2", side="S")])}
_PINS = [PinRef("A", "1"), PinRef("A", "2")]


def test_the_feed_side_is_the_other_vertical_side() -> None:
    assert (sides.DRIVE_SIDE, sides.FEED_SIDE) == ("S", "N")


@pytest.mark.parametrize(("drive", "driving"), [("S", {PinRef("A", "2")}), ("N", {PinRef("A", "1")})])
def test_south_pins_follow_the_drive_side(monkeypatch: pytest.MonkeyPatch, drive: str, driving: set[PinRef]) -> None:
    monkeypatch.setattr(topology_fans, "DRIVE_SIDE", drive)
    assert topology_fans._south(_PINS, _SYMS) == driving


@pytest.mark.parametrize(("drive", "feed", "facing"), [("S", "N", True), ("N", "S", False)])
def test_hops_face_by_the_drive_and_feed_sides(monkeypatch: pytest.MonkeyPatch, drive: str, feed: str, *, facing: bool) -> None:
    monkeypatch.setattr(topology_boxchain, "DRIVE_SIDE", drive)
    monkeypatch.setattr(topology_boxchain, "FEED_SIDE", feed)
    drawn: Any = {
        "a": SimpleNamespace(id="a", pins=[SimpleNamespace(id="1", side="S")]),
        "b": SimpleNamespace(id="b", pins=[SimpleNamespace(id="1", side="N")]),
    }
    ends: Any = {"n": [SimpleNamespace(pin=PinRef("a", "1")), SimpleNamespace(pin=PinRef("b", "1"))]}
    hops: Any = {("a", "b"): ["n"]}
    assert topology_boxchain._facing("a", "b", hops, ends, drawn) is facing
