"""EARTH-12: a core that is not GNYE on a PE-role port is one fact."""

import pytest

from fransys_model.derive import core_on_pe_not_gnye
from fransys_model.elecdef import PinRole


@pytest.mark.parametrize(
    ("colour", "roles", "expected"),
    [
        ("BN", [PinRole.PE], True),
        ("BN", [None, PinRole.PE], True),
        ("GNYE", [PinRole.PE], False),
        ("SH", [PinRole.PE], False),
        ("BN", [None], False),
        ("BN", [], False),
    ],
)
def test_the_fact_is_a_non_gnye_colour_with_a_pe_role(colour: str, roles: list[PinRole | None], *, expected: bool) -> None:
    assert core_on_pe_not_gnye(colour, roles) is expected
