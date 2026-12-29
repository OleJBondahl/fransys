"""`device_coil`: the one coil of the device whose designation a contact prints (R6614)."""

from typing import Any

import pytest
from plant import Plant

from fransys_model.derive import device_coil
from fransys_model.kernel import make_id
from fransys_model.vocab import FunctionKind, PartCategory
from fransys_model.vocab.templates import Part


def _relay(coils: int):
    """A head with `coils` coils and a make contact, and an add-on block with a break contact; the model, coils and contacts."""
    plant = Plant()
    fields: dict[str, Any] = {"manufacturer": "Example Co", "description": "Invented", "category": PartCategory.ELECTROMECHANICAL, "class_code": "K"}
    plant.add(*(parts := [Part(id=make_id(Part, (n,)), key=(n,), mpn=f"EXAMPLE-{n}", **fields) for n in ("head", "block")]))
    head = plant.item("head", part=parts[0].id)
    made = [plant.function(head, f"coil-{n}", kind=FunctionKind.COIL) for n in range(coils)]
    own = plant.function(head, "no", kind=FunctionKind.CONTACT_MAKE)
    added = plant.function(plant.item("block", part=parts[1].id, parent=head), "nc", kind=FunctionKind.CONTACT_BREAK)
    return plant.model(), made, (own, added)


@pytest.mark.parametrize("coils", [0, 1, 2])
def test_a_contact_of_the_device_or_of_its_add_on_block_names_the_one_coil(coils: int) -> None:
    model, made, contacts = _relay(coils)
    assert [device_coil(model, c) for c in contacts] == [made[0] if coils == 1 else None] * 2
