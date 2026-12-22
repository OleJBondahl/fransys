"""`check_supplies`: one name is one supply, one potential belongs to one supply."""

import pytest
from plant import Plant
from test_el4_connectivity_facts import _supply

from fransys_model.checks.supplies import check_supplies


@pytest.mark.rule("G01-CONNECTED")
@pytest.mark.parametrize(
    ("name", "rails", "code"),
    [
        pytest.param("A", ("24V", "0V"), "SUPPLY_DIFFERS", marks=pytest.mark.rule("SUPPLY-ONE-MEANING"), id="SUPPLY-ONE-MEANING"),
        ("B", ("24V",), "POTENTIAL_IN_TWO_SUPPLIES"),
    ],
)
def test_a_second_declaration_that_contradicts_the_first(name: str, rails: tuple[str, ...], code: str) -> None:
    plant = Plant()
    plant.add(_supply("s1", "A", "24V"), _supply("s2", name, *rails))
    assert {f.code for f in check_supplies(plant.model())} == {code}
