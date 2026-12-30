"""`listing_rules`: the rule set a stored version-1 listing was cut under (LS2, model-0289)."""

import pytest

from fransys_model.derive.baseline import (
    OLDEST_VERIFIABLE,
    RULES_BY_RELEASE,
    ListingRules,
    listing_rules,
    rules_moved_in,
)
from fransys_model.derive.baseline_rules import version_key


def test_the_table_is_ordered_oldest_first_and_ends_at_today() -> None:
    keys = [version_key(row.first) for row in RULES_BY_RELEASE]
    assert keys == sorted(keys)
    assert RULES_BY_RELEASE[0].first == OLDEST_VERIFIABLE
    assert RULES_BY_RELEASE[-1].rules == ListingRules(own_root_designation=False, mates=False, facts=False)


def test_the_oldest_verifiable_release_has_not_the_holder_rule() -> None:
    rules = listing_rules(10, "0.13.8")
    assert rules == ListingRules(holder_designation=False, own_root_designation=False, mates=False, facts=False)


@pytest.mark.parametrize("version", ["0.18.2", "0.18.4", "0.19.10"])
def test_the_holder_rule_release_and_later_have_the_holder_rule(version: str) -> None:
    assert listing_rules(10, version) == ListingRules(own_root_designation=False, mates=False, facts=False)


@pytest.mark.parametrize(("listing_version", "version"), [(10, "0.13.7"), (10, "0.9.0"), (10, ""), (10, "unreadable"), (5, "0.19.8"), (29, "0.19.8")])
def test_a_release_older_than_the_table_or_another_listing_version_has_no_rules(listing_version: int, version: str) -> None:
    assert listing_rules(listing_version, version) is None


def test_versions_compare_as_numbers_not_text() -> None:
    assert listing_rules(10, "0.13.14") == listing_rules(10, "0.13.8")
    assert listing_rules(10, "0.13.8") is not None
    assert version_key("0.13.14") > version_key("0.13.8")


def test_listing_versions_6_and_7_are_one_rule_set() -> None:
    """The 7 bump moved no listing text (model-0428): a version-6 revision reads under the same rules."""
    assert listing_rules(6, "0.22.4") == listing_rules(14, "0.22.4") == ListingRules(own_root_designation=False, mates=False, facts=False)
    assert listing_rules(22, "0.28.0") == listing_rules(23, "0.29.0") == ListingRules(mates=False, facts=False)
    assert listing_rules(24, "0.29.0") == ListingRules(facts=False)
    assert listing_rules(25, "0.29.0") == listing_rules(26, "0.29.0") == listing_rules(27, "0.29.0") == ListingRules()


@pytest.mark.parametrize(
    ("version", "moved"),
    [
        ("0.13.8", "0.18.2 and a release after 0.28.0"),
        ("0.18.1", "0.18.2 and a release after 0.28.0"),
        ("0.28.0", "a release after 0.28.0"),
    ],
)
def test_the_release_that_moved_each_rule_is_named(version: str, moved: str) -> None:
    rules = listing_rules(10, version)
    assert rules is not None
    assert rules_moved_in(rules) == moved
