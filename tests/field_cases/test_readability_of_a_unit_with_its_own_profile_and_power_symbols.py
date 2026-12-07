"""Field case: a unit with its own layout profile and DC power symbols, reported by fr.readability.
The bug: fr.readability raised KeyError on a page id, since power leads came from the top run for a page the unit run replaced.
Fixed by layout-0260, the report holds each page once, by the run that drew it, with that run's power leads."""

from typing import Any, NamedTuple

import fransys as fr
import pytest
from _field_designs import fc_unit
from _model_build_cover import cabinet_document
from fransys.colours import BU

WIRE = (BU, 0.5)
PAGES = [0, 12]  # crossings per page: the pumps stair on the second
FEEDS = {1: "43", 2: "13", 3: "23"}  # pole -> the card pin its make throw feeds


class _Psu(NamedTuple):
    psu: Any


@fc_unit("demo-control", title="Control", number="N-1")
def _control(d: Any) -> _Psu:
    d.layout.profile(hide_unused_pins=True)
    with d.function("B", "Group"):
        psu = d.device("T1", "DEMO-PSU-24")
        lamps = [d.device(f"P{i}", "DEMO-LAMP-24") for i in range(5)]
        inputs = [d.device(f"D{i}", "DEMO-PLC-DI-2") for i in range(5)]
    d.ac_supply("MAINS", 230, psu.input["L"], n=psu.input["N"])
    d.dc_supply("S", psu)
    # a PSU pin takes two conductors: each output fans out through one bridged run (5 lamps, 5 inputs, 3 contacts on +; 5 lamps, 3 pump lamps on -)
    plus = d.terminal_strip("X1", "DEMO-TB-2.5").run("P24", 14, bridged=True)
    minus = d.terminal_strip("X2", "DEMO-TB-2.5").run("P0", 9, bridged=True)
    fr.series(psu.output["+"], plus[1].outer, wire=WIRE)
    fr.series(psu.output["-"], minus[1].outer, wire=WIRE)
    for i, (lamp, di) in enumerate(zip(lamps, inputs, strict=True)):
        fr.series(plus[2 + i].inner, lamp["1"], wire=WIRE)
        fr.series(plus[7 + i].inner, di.di_1["1"], wire=WIRE)
        fr.series(minus[2 + i].inner, lamp["2"], wire=WIRE)
    with d.function("PLC", "Outputs"):
        card = d.device("KE1", None, pins=("13", "14", "23", "24", "43", "44"), external=True)
    with d.function("K", "Relay"):
        relay = d.device("K1", "DEMO-RLY-4CO-24")
    for pole, pin in FEEDS.items():
        with d.function(f"Q{pole}", f"Pump {pole}"):
            lamp = d.device(f"H{pole}", "DEMO-LAMP-24")
            contact = getattr(relay, f"co_{pole}")
            fr.series(plus[11 + pole].inner, contact[f"{pole}1"], wire=WIRE)
            fr.series(contact[f"{pole}2"], lamp.lamp["1"], wire=WIRE)
            fr.series(minus[6 + pole].inner, lamp.lamp["2"], wire=WIRE)
            fr.series(contact[f"{pole}4"], card[pin], wire=WIRE)
    return _Psu(psu)


@pytest.fixture(scope="module")
def built() -> fr.BuildResult:
    d = fr.design("demo_parts")
    d.add(_control, "U1")
    return fr.build(d, cabinet_document("demo-control"))


def test_readability_reports_a_unit_with_its_own_profile_and_power_symbols(
    built: fr.BuildResult,
) -> None:
    report = fr.readability(built)
    assert [page.wire_crossings for page in report.pages] == PAGES


def test_a_make_throw_whose_pin_faces_away_from_its_card_pin_is_still_drawn(built: fr.BuildResult) -> None:
    found = fr.check(built)
    assert [f for f in found if f.code in ("PLACEMENT_PROBLEM", "CONNECTION_NOT_DRAWN")] == []
