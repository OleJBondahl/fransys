"""The refusals of a mate between two units (R6580): a wrong end, a wired pin with no partner."""

from connector_builders import make_connector
from plant import Plant

from fransys_model.checks.units import check_units
from fransys_model.kernel import make_id
from fransys_model.vocab.connectivity import Mate
from fransys_model.vocab.enums import FunctionKind


def _codes(plant: Plant) -> list[str]:
    return sorted(f.code for f in check_units(plant.model()) if f.code.startswith("MATE_"))


def _mate(plant: Plant, a, b) -> None:
    plant.add(Mate(id=make_id(Mate, ("m",)), key=("m",), a=a, b=b))


def _pair(b_pins: tuple[str, ...]):
    plant = Plant()
    plant.item("p")
    plant.item("j")
    plug, pins = make_connector(plant, ("p", "x1"), ("1", "2"))
    jack, _ = make_connector(plant, ("j", "x1"), b_pins)
    _mate(plant, plug, jack)
    return plant, pins


def test_a_wired_pin_with_no_partner_is_refused_and_an_unwired_one_is_not() -> None:
    plant, pins = _pair(("1",))
    assert _codes(plant) == []
    far = plant.port(plant.function(plant.item("s"), "f"), "1")
    plant.wire(pins["2"], far, key="w")
    assert _codes(plant) == ["MATE_PIN_MISSING"]


def test_a_mate_on_a_coil_is_refused() -> None:
    plant = Plant()
    plant.item("p")
    item = plant.item("k")
    plug, _ = make_connector(plant, ("p", "x1"), ("1",))
    _mate(plant, plug, plant.function(item, "coil", kind=FunctionKind.COIL))
    assert _codes(plant) == ["MATE_NOT_CONNECTOR"]
