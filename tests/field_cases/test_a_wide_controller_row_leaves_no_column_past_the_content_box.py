"""The W06 wide controller row: a design builder that other tests import by name (`_control`).
It asserts that no connection is undrawn and that no route fails."""

from typing import Any, NamedTuple

import fransys as fr
import pytest
from _factory import salted
from _field_designs import fc_unit
from _model_build_cover import unit_document

# KI-278: the W06 build has 2 conductors with no path
# KI-467: LABEL_NO_ROOM at salts b to e in the bridged-strip build (TRACE-ROOTS-U-2)
_SIGNALS, _GROUPS, _CHAINS = 10, 20, 15


class _Strips(NamedTuple):
    X4: Any


@fc_unit("demo-control", title="Control", number="N-1")
def _control(d: Any) -> _Strips:
    d.layout.profile(hide_unused_pins=True)  # the unit's own profile (model-0192)
    x4, x5, x6 = (d.terminal_strip(name, "DEMO-TB-2.5") for name in ("X4", "X5", "X6"))
    plus, minus = x4.run("24V", bridged=True), x5.run("0V", bridged=True)
    ctrl = d.device("U2", "DEMO-CTRL-20P")
    fr.series(plus, getattr(ctrl.supply, "+"), wire=("RD", 0.75))
    fr.series(minus, getattr(ctrl.supply, "-"), wire=("BK", 0.75))
    with d.group("DRV", "Drives"):
        for n in range(1, _SIGNALS + 1):
            fr.series(getattr(getattr(ctrl, f"s{n}"), f"SIGNAL_CHANNEL_{n:02d}"), x6[n].inner, wire=("WH", 0.75))
    with d.group("CH", "Chains"):
        for n in range(1, _CHAINS + 1):
            coil = d.device(f"KC{n}", "DEMO-CTR-3P-24").coil
            first, second = (d.device(f"B{n}{m}", "DEMO-PB-NC").sw for m in (1, 2))
            fr.series(plus, first.A, wire=("RD", 0.75))
            fr.series(first.B, second.A, wire=("RD", 0.75))
            fr.series(second.B, coil.A1, wire=("RD", 0.75))
            fr.series(coil.A2, minus, wire=("BK", 0.75))
    for n in range(1, _GROUPS + 1):
        with d.group(f"G{n}", f"Group {n}"):
            relay = d.device(f"K{n}", "DEMO-RLY-2CO-24")
            pin = getattr(getattr(ctrl, f"s{n}"), f"SIGNAL_CHANNEL_{n:02d}")
            fr.series(pin, relay.coil.A1, wire=("RD", 0.75))
            fr.series(relay.coil.A2, minus, wire=("BK", 0.75))
            fr.series(plus, relay.co_1[11], wire=("RD", 0.75))
            fr.series(relay.co_1[14], x6[n + 20].inner, wire=("RD", 0.75))
    return _Strips(x4)


def _built() -> fr.BuildResult:
    d = fr.design("demo_parts")
    d.add(_control, "U1")
    return fr.build(d, unit_document("demo-control"))


def test_a_wide_controller_rows_bridged_rails_are_drawn_joined() -> None:
    """KI-369, R1061: the bridge members' coil legs meet only through the bridge, so no connection of the build is undrawn."""
    assert [f.code for f in _built().findings if f.code == "CONNECTION_NOT_DRAWN"] == []


@pytest.mark.rule("PARALLEL-FIRST-PLUMB")
def test_two_columns_that_each_hang_on_a_box_pin_stay_two_columns() -> None:
    """R7068.1: joined, one of the two coils cannot reach its box pin, and a tag crosses the box."""
    assert [f.code for f in _built().findings if f.code == "TAG_ACROSS_BODY"] == []


@pytest.mark.rule("POWER")
@pytest.mark.parametrize("salt", ["-", "a", "b", "c", "d", "e"])
def test_a_bridged_strip_draws_each_terminals_own_wires_and_no_route_fails(salt: str) -> None:
    """R1141: the bridges leave the drawing's nets, so the 20 X5 0V terminals are not one net that cannot route.

    KI-407, R1194: a copy alone on its page stands at the trunk end its pin's drop ends at, so no wire end dangles.
    """

    with salted(salt):
        assert [f.code for f in _built().findings if f.code == "DANGLING_WIRE_END"] == []
