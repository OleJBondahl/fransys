"""NUMBER-SPLIT (R5301): `assign` and `numbering_findings` are the two halves of numbering; `reserved` travels as a value."""

from plant import Plant

from fransys_model.derive.designation_label import own_designation_or_none
from fransys_model.derive.passes.numbering import assign, numbering_findings
from fransys_model.vocab.tables import items
lazy from fransys_model.kernel import Model


def _model() -> Model:
    plant = Plant()
    part_id = plant.part("R")
    plant.item("r1", part=part_id)
    plant.item("r2", part=part_id)
    return plant.model()


def test_assign_numbers_and_the_findings_half_reports_none_for_a_clean_model() -> None:
    """Catches an assignment half that leaves an item unnumbered or a findings half that reports a clean model."""
    model = _model()
    assigned, reserved = assign(model)
    assert assigned != model
    assert sorted(text for item in items(assigned).values() if (text := own_designation_or_none(assigned, item))) == ["R1", "R2"]
    assert numbering_findings(assigned, reserved) == ()


def test_the_findings_half_takes_reserved_as_a_value() -> None:
    """Catches a findings half that recomputes `reserved`: a changed value must change the findings."""
    assigned, reserved = assign(_model())
    taken = frozenset(text for item in items(assigned).values() if (text := own_designation_or_none(assigned, item)) is not None)
    assert taken
    assert numbering_findings(assigned, reserved) == ()
    held = dict.fromkeys(reserved, taken)
    assert numbering_findings(assigned, held) != ()
