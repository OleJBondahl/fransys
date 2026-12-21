"""A device tag typed `K 1`, `K;1` or `k1`, or a location or function tag typed `k1` (not IEC 81346 spelling) is refused.
The error names the fix in refdef's words: what to remove, or the spelling refdef repairs (R5642, ADOPT-DES)."""

lazy from collections.abc import Callable

import fransys as fr
import pytest
from _field_designs import fc_design

TAGS = [("K 1", "remove the space"), ("K;1", "remove ';'"), ("k1", "write K1")]


def refusal(call: Callable[[], object]) -> str:
    """The text of the `AuthorError` the call raises; empty when it raises none."""
    try:
        call()
    except fr.AuthorError as error:
        return str(error)
    return ""


@pytest.mark.parametrize(("tag", "fix"), [("k1", "write K1")])
def test_a_location_or_function_tag_in_lower_case_is_refused_naming_the_fix(tag: str, fix: str) -> None:
    d = fc_design("Tags")
    assert fix in refusal(lambda: d.location(tag, "x"))
    assert fix in refusal(lambda: d.group(tag, "x").__enter__())


@pytest.mark.parametrize(("tag", "fix"), TAGS)
def test_a_device_tag_off_the_iec_spelling_is_refused_naming_the_fix(tag: str, fix: str) -> None:
    d = fc_design("Tags")
    assert fix in refusal(lambda: d.device(tag, "DEMO-CONN-2P"))


@pytest.mark.parametrize("tag", ["CAB", "X6A", "K01", "K1"])
def test_an_ordinary_label_stays_legal(tag: str) -> None:
    d = fc_design("Tags")
    assert refusal(lambda: d.location(tag, "x")) == ""
