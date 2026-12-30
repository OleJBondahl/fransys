"""`listing(model, unit, rules=...)` cuts the text under the rules that moved (LS2, model-0289).

Today's rules give the bytes the goldens hold; each rule off gives the text of the release
that predates it. The fixture is `listing_golden_cases._all_moves`, built once by the factory.
"""

import json
from typing import Any

import pytest
from listing_golden_cases import _all_moves

from fransys_model.derive import baseline
from fransys_model.derive.baseline_unchecked import UNPRINTABLE
from fransys_model.vocab.tables import units
lazy from fransys_model.kernel import Id
lazy from fransys_model.vocab.core import Unit


@pytest.fixture
def model() -> Any:
    return _all_moves()


def _c1(model: Any) -> Id[Unit]:
    return next(uid for uid, u in units(model).items() if u.key == ("C1", "unit"))


def _ends(model: Any, rules: baseline.ListingRules) -> set[str]:
    listing = json.loads(baseline.dumps(baseline.listing(model, _c1(model), rules)))
    return {e for row in listing["conductors"] for e in (row["a"], row["b"])}


@pytest.mark.parametrize("unit", [None, "C1"], ids=["None", "unit1"])
def test_default_rules_are_todays_rules(model: Any, unit: str | None) -> None:
    uid = None if unit is None else _c1(model)
    today = baseline.dumps(baseline.listing(model, uid))
    assert today == baseline.dumps(baseline.listing(model, uid, baseline.ListingRules()))


def test_a_contact_block_reads_its_holders_designation_today(model: Any) -> None:
    assert {"-S1:11", "-S1:12"} <= _ends(model, baseline.ListingRules())


def test_an_untagged_block_cannot_print_before_0_18_2_and_is_marked_unprintable(model: Any) -> None:
    """The block was numbered then; today's model holds no number for it: its ends are marked."""
    ends = _ends(model, baseline.ListingRules(holder_designation=False))
    assert {f"{UNPRINTABLE}:11", f"{UNPRINTABLE}:12"} <= ends
    assert "-S1:11" not in ends


def test_a_listing_below_version_5_has_no_rules():
    assert baseline.listing_rules(5, "0.19.10") is None
    assert baseline.listing_rules(1, "0.19.8") is None
    assert baseline.listing_rules(7, "0.19.10") == baseline.ListingRules(own_root_designation=False, mates=False, facts=False)
