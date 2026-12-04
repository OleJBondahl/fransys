"""Listing goldens (LISTING-STABILITY LS1): a text rule that moves a release listing shows here.

`tests/golden/listing/` holds the demo cabinet and board, and `all_moves`, one fixture with a bar,
a tagged instance, a contact block under a head, a cross-unit wire and
"""

import json

import pytest
from listing_golden_cases import GOLDEN_DIR, cases

_NAMES = sorted(p.name for p in GOLDEN_DIR.glob("*.json"))  # the names are the golden files; the test below proves they equal the cases


@pytest.fixture(scope="module")
def golden_cases() -> dict[str, str]:
    return cases()


def test_every_golden_file_has_a_case_and_back(golden_cases: dict[str, str]) -> None:
    assert set(_NAMES) == set(golden_cases)


@pytest.mark.parametrize("name", _NAMES)
def test_the_listing_equals_its_golden(name: str, golden_cases: dict[str, str]) -> None:
    assert golden_cases[name] == (GOLDEN_DIR / name).read_text(encoding="utf-8")


def test_a_contact_block_prints_its_holders_designation(golden_cases: dict[str, str]) -> None:
    """model-0222: the block's conductor end reads `-S1:11`, the head's designation."""
    listing = json.loads(golden_cases["all_moves.C1-unit.json"])
    ends = {e for row in listing["conductors"] for e in (row["a"], row["b"])}
    assert {"-S1:11", "-S1:12"} <= ends
