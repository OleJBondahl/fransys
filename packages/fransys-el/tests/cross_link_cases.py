"""Small own cases for the cross-link rows (extras beside the study rows), with their solve helper.

Invented demo data only (invariant 6). A coil stands for the lamp; the supply and the controller
are generic boxes the kit picks (P7.1 B).
"""

from typing import TYPE_CHECKING, Any, NamedTuple

import fransys as fr
from _factory import built
from fransys.colours import BU
from ring_cases import channels_model, drawn_supply_model, solved

if TYPE_CHECKING:
    from fransys_model.kernel import Model

__all__ = [
    "NumberMovedError",
    "channels_model",
    "drawn_supply_model",
    "named",
    "pilot_model",
    "seal_in_model",
    "solved",
    "two_units_model",
]


class NumberMovedError(Exception):
    """The measured number is not the one a strict xfail names: it is no AssertionError."""


def named(got: object, want: object, what: str) -> None:
    """Raise `NumberMovedError` unless `got` is `want`: an xfail then holds for that number only."""
    if got != want:
        msg = f"{what}: measured {got}, the xfail names {want}; re-measure and re-rule"
        raise NumberMovedError(msg)


def seal_in_model() -> Model:
    """S2 in series with S1 parallel to K1's own contact, then the coil (nontree 1)."""
    d = fr.design("demo_parts")
    supply = d.terminal_strip("X1", "DEMO-TB-2.5", 2)
    s1, s2 = d.device("S1", "DEMO-PB-NO"), d.device("S2", "DEMO-PB-NO")
    k1 = d.device("K1", "DEMO-RLY-2CO-24")
    with d.function("SEAL", "Seal-in"):
        fr.series(supply[1], s2.sw, s1.sw, k1.coil, supply[2], wire=(BU, 0.75))
        fr.series(s2.sw["B"], k1.co_1["11"], wire=(BU, 0.75))
        fr.series(k1.co_1["14"], k1.coil["A1"], wire=(BU, 0.75))
    return built(d).model


def pilot_model(*, crossed: bool = False) -> Model:
    """A coil K1 and a second coil K2 (the lamp) on one supply; K2 returns through K1's contact.

    `crossed` plants a third coil K3 from the lamp's far end back to the supply, which crosses.
    """
    d = fr.design("demo_parts")
    supply = d.terminal_strip("X1", "DEMO-TB-2.5-TWIN", 2)
    k1, k2 = d.device("K1", "DEMO-RLY-2CO-24"), d.device("K2", "DEMO-RLY-2CO-24")
    with d.function("PILOT", "Pilot beside its coil"):
        fr.series(supply[1], k1.coil, supply[2], wire=(BU, 0.75))
        fr.series(supply[1], k2.coil, k1.co_1["11"], wire=(BU, 0.75))
        fr.series(k1.co_1["14"], supply[2], wire=(BU, 0.75))
        if crossed:
            k3 = d.device("K3", "DEMO-RLY-2CO-24")
            fr.series(k2.coil["A2"], k3.coil["A1"], wire=(BU, 0.75))
            fr.series(k3.coil["A2"], k1.coil["A1"], wire=(BU, 0.75))  # chained pin to pin: a point takes 2 (R1266)
    return built(d).model


class _Io(NamedTuple):
    x1: fr.TerminalStrip


@fr.unit("blk", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _block(d: Any) -> _Io:
    x1 = d.terminal_strip("X1", "DEMO-TB-2.5", 2, interface=True)
    load = d.device("K9", "DEMO-RLY-2CO-24")
    fr.series(x1[1].inner, load.coil["A1"], wire=(BU, 0.75))
    fr.series(x1[2].inner, load.coil["A2"], wire=(BU, 0.75))
    return _Io(x1)


def two_units_model() -> Model:
    """One contact K1 feeds the same load in units BLK2 and BLK1; the returns rejoin (nontree 4)."""
    d = fr.design("demo_parts")
    k1 = d.device("K1", "DEMO-RLY-2CO-24")
    u0, u1 = d.add(_block, "BLK2"), d.add(_block, "BLK1")
    with d.function("FEED", "Feed"):
        fr.series(k1.co_1["14"], u0.x1[1].outer, wire=(BU, 0.75))
        fr.series(k1.co_1["14"], u1.x1[1].outer, wire=(BU, 0.75))
        fr.series(u0.x1[2].outer, u1.x1[2].outer, wire=(BU, 0.75))
    return built(d).model
