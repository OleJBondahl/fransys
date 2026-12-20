"""The `supply_system` core kind: `SupplySystem`, `Rail`, `Current`.

Decision model-0075; `docs/archive/specs/2026-09-25-model-review.md` Q2, Storage.
Invented data only.
"""

from decimal import Decimal
from typing import Any

import pytest

from fransys_model.elecdef import Current
from fransys_model.kernel import (
    Draft,
    FreezeError,
    Origin,
    SchemaError,
    freeze,
    make_id,
)
from fransys_model.vocab import Rail, SupplySystem

_ORIGIN = Origin(file="test_supply_system.py", line=1, note="fixture")


def _system(key: str, rails: Any, **fields: Any) -> SupplySystem:
    return SupplySystem(id=make_id(SupplySystem, (key,)), key=(key,), name=key, rails=rails, **fields)


def _freeze(*records: Any) -> Any:
    draft = Draft()
    draft.extend(records, origin=_ORIGIN)
    return freeze(draft)


def test_a_dict_of_rails_is_refused_at_freeze() -> None:
    """A `dict` for `rails` is one `SchemaError` in a `FreezeError`."""
    with pytest.raises(FreezeError) as excinfo:
        _freeze(_system("400V", {"L1": Rail(max_v=Decimal(230), phase=0)}, current=Current.AC))
    (error,) = excinfo.value.errors
    assert type(error) is SchemaError
    assert str(error) == "SupplySystem.rails: expected frozendict, got dict"


@pytest.mark.parametrize(
    ("current", "rail", "text"),
    [
        (Current.DC, Rail(max_v=Decimal(24), phase=60), "DC and cannot have a phase"),
        (Current.AC, Rail(max_v=Decimal(-5), phase=0), "cannot be negative"),
    ],
    ids=["dc-with-phase", "ac-negative-max-v"],
)
def test_a_supply_refuses_a_dc_phase_and_a_negative_ac_max_v(current: Current, rail: Rail, text: str) -> None:
    with pytest.raises(SchemaError, match=text):
        _system("x", frozendict({"R": rail}), current=current)


def test_two_supplies_of_one_name_and_rail_tie_on_the_authoring_key_not_the_id() -> None:
    """Catches the supply picked by Id hash: it would differ between salts."""
    from fransys_model.vocab.tables import supply_of_potential

    rails = frozendict({"L1": Rail(max_v=Decimal(230), phase=0)})
    both = [SupplySystem(id=make_id(SupplySystem, (k,)), key=(k,), name="S", current=Current.AC, rails=rails) for k in "hgfedcba"]
    chosen = supply_of_potential(_freeze(*both), "L1")
    assert chosen is not None
    assert chosen.key == ("a",)
