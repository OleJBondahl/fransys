"""Field case: four two-wire sensors, each wired to two pins of one controller connector.
The bug: the sensors stood at the far end of the controller's row and their wires ran the width of the page (BOX-BY-ITS-PINS)."""

from typing import Any, NamedTuple

import fransys as fr
import pytest
from _box_stand_case import WIRE, build, on_pins, quiet
from _model_build_cover import unit_document
from fransys_el import symbol_kit
from fransys_el.placement_sides import box_sides

from electrical_symbols import LIBRARY


def _fill(d: fr.Design) -> None:
    with d.group("G1", "Controller"):
        k = d.device("KE1", "DEMO-CTRL-26")
    with d.group("G2", "Sensors"):
        for i in range(4):
            s = d.device(f"B{i + 1}", "DEMO-SENSOR-2W")
            first, second = (getattr(k.out, f"OUT{2 * i + n:02d}") for n in (1, 2))
            fr.series(first, s.sig[1], wire=WIRE)
            fr.series(s.sig[2], second, wire=WIRE)
    d.unused(*[getattr(k.out, f"OUT{n:02d}") for n in range(9, 27)])


@pytest.mark.rule("BOX-BY-ITS-PINS")
def test_four_sensors_stand_on_their_pins_with_straight_wires_and_no_marker() -> None:
    on_pins(_fill, 8)


def test_a_refused_hung_box_draws_every_connection() -> None:
    """Crosswise sensors: the host pins do not rise in marking order, so each is a card (R6592 ruling 1)."""

    def crossed(d: fr.Design) -> None:
        k = d.device("KE1", "DEMO-CTRL-26")
        for i in range(4):
            sensor = d.device(f"B{i + 1}", "DEMO-SENSOR-2W")
            fr.series(getattr(k.out, f"OUT{2 * i + 2:02d}"), sensor.sig[1], wire=WIRE)
            fr.series(sensor.sig[2], getattr(k.out, f"OUT{2 * i + 1:02d}"), wire=WIRE)
        d.unused(*[getattr(k.out, f"OUT{n:02d}") for n in range(9, 27)])

    quiet(build(crossed))


class _Io(NamedTuple):
    b1: Any


@fr.unit("demo-sensor", revision=1, interface_version=1, date="2026-01-01", text="first", by="AB")
def _sensor(d: fr.Design) -> _Io:
    return _Io(d.device("B1", "DEMO-SENSOR-2W", interface=True))


def test_a_box_keeps_its_sides_beside_a_larger_host_in_another_unit() -> None:
    def outside(d: fr.Design) -> None:
        k, sensor = d.device("KE1", "DEMO-CTRL-26"), d.add(_sensor, "U1").b1
        fr.series(k.out.OUT01, sensor.sig[1], wire=WIRE)
        fr.series(sensor.sig[2], k.out.OUT02, wire=WIRE)

    model = build(outside, unit_document("demo-sensor")).model
    picks = symbol_kit(model, LIBRARY)
    box = min(picks.values(), key=lambda pick: len(pick.ports))
    assert sorted(box_sides(model, picks, box, list(box.ports.values()))) == ["n", "s"]
