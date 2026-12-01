"""`change_identity` renders the three identity shapes of a `Change` bullet (reports-0004)."""

import pytest

from fransys_model.derive.baseline import change_identity


def test_a_unit_is_its_instance_and_name() -> None:
    assert change_identity("units", ("u1", "Pump")) == "`u1` (Pump)"


@pytest.mark.parametrize("section", ["conductors", "mates"])
def test_a_conductor_or_a_mate_is_between_its_two_ends(section: str) -> None:
    assert change_identity(section, ("a", "b")) == "between `a` and `b`"


def test_any_other_section_is_one_backticked_subject() -> None:
    assert change_identity("items", ("x",)) == "`x`"
