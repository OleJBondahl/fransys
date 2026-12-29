"""NODE_ACROSS_UNIT_BOUNDARY: one finding per declared net across a unit boundary, no cascade."""

from typing import TYPE_CHECKING

from plant import Plant

from fransys_model.checks.connectivity import check_connectivity
from fransys_model.checks.units import check_units
from fransys_model.vocab.enums import NetClass
lazy from fransys_model.vocab.connectivity import Node
lazy from fransys_model.vocab.core import Terminal

if TYPE_CHECKING:
    from fransys_model.kernel import Finding, Id


def _plant(*, net_inside: bool = False, net_class: NetClass = NetClass.GENERIC) -> tuple[Plant, Id[Node], Id[Terminal]]:
    """Unit `inner` in `outer`; a boundary pin `j` and a pin `x`, joined by the net EXT_A."""
    plant = Plant()
    outer = plant.unit("outer", name="outer")
    inner = plant.unit("inner", name="inner", parent=outer)
    plant.item("z", unit=outer)  # keeps `inner` from being standalone
    plant.item("j", unit=inner)
    plant.item("x", unit=inner if net_inside else outer)
    j, x = plant.pin("j", "f", "1"), plant.pin("x", "f", "1")
    plant.boundary(inner, plant.function_id("j", "f"))
    return plant, plant.net("n", (j, x), name="EXT_A", net_class=net_class), j


def _found(plant: Plant) -> list[Finding]:
    model = plant.model()
    return [*check_connectivity(model), *check_units(model)]


def _codes(plant: Plant) -> list[str]:
    return [f.code for f in _found(plant)]


def test_a_net_across_a_boundary_gives_one_error_naming_net_and_pin() -> None:
    plant, net, j = _plant()
    (found,) = [f for f in _found(plant) if f.code == "NODE_ACROSS_UNIT_BOUNDARY_OPEN"]
    assert found.subjects == (net, j)
    assert "EXT_A" in found.message
    assert "fr.series" in found.fix


def test_the_cascade_is_not_reported_for_that_net() -> None:
    codes = _codes(_plant()[0])
    assert "NODE_ACROSS_UNIT_BOUNDARY_OPEN" in codes
    assert "NODE_UNREALISED" not in codes


def test_a_net_inside_one_unit_gives_no_crossing_finding() -> None:
    assert not {c for c in _codes(_plant(net_inside=True)[0]) if c.startswith("NODE_ACROSS_UNIT_BOUNDARY")}


def test_a_net_inside_one_unit_in_two_pieces_still_gives_the_finding() -> None:
    """Can-fail partner of the NODE_UNREALISED suppression."""
    assert "NODE_UNREALISED" in _codes(_plant(net_inside=True)[0])


def test_a_joined_boundary_pin_makes_the_crossing_a_warning() -> None:
    """A wire carries `j` across, so only the net is unrealised: WARNING, not ERROR."""
    plant = Plant()
    outer = plant.unit("outer", name="outer")
    inner = plant.unit("inner", name="inner", parent=outer)
    for key, unit in (("z", outer), ("j", inner), ("x", outer), ("w", outer)):
        plant.item(key, unit=unit)
    j, x, w = (plant.pin(key, "f", "1") for key in ("j", "x", "w"))
    plant.boundary(inner, plant.function_id("j", "f"))
    plant.net("n", (j, x), name="EXT_A")
    plant.wire(j, w, key="wire")
    (found,) = [f for f in _found(plant) if f.code == "NODE_ACROSS_UNIT_BOUNDARY_JOINED"]
    assert found.severity.value == "warning"


def test_a_pe_net_across_units_is_no_crossing() -> None:
    """The same plant on a GENERIC net gives the finding, so the PE silence is told apart."""
    assert "NODE_ACROSS_UNIT_BOUNDARY_OPEN" in _codes(_plant()[0])
    assert "NODE_ACROSS_UNIT_BOUNDARY_OPEN" not in _codes(_plant(net_class=NetClass.PE)[0])
