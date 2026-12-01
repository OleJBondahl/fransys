"""VALUE-TEXT: a part's value prints as the tag slot's second line (R4190, R4199); one home, `tag_lines`."""

from dataclasses import replace

import pytest
from plant import Plant

from fransys_model.derive import printed_tag
from fransys_model.derive.passes.numbering import number
from fransys_model.vocab.enums import FunctionKind


def _resistor_tag(value: str) -> str:
    plant = Plant()
    part_id = plant.part("R")
    plant.records = [replace(r, value=value) if r.id == part_id else r for r in plant.records]
    item = plant.item("r", part=part_id)
    function = plant.function(item, "r", kind=FunctionKind.GENERIC)
    model, _ = number(plant.model())
    return printed_tag(model, function)


@pytest.mark.rule("VALUE-TEXT")
def test_a_part_with_a_value_prints_it_as_the_tags_second_line() -> None:
    assert _resistor_tag("10k") == "-R1\n10k"


def test_a_part_without_a_value_prints_the_designation_alone() -> None:
    assert _resistor_tag("") == "-R1"
