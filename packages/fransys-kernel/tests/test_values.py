"""Tests for `kernel.values`."""

import re
from collections import namedtuple
from decimal import Decimal
from enum import Enum

import pytest

from fransys_kernel import ValueTypeError, register_enum
from fransys_kernel.values import check_value

_Point = namedtuple("_Point", "x y")  # noqa: PYI024 -- deliberate fixture the kernel must reject


class _Loose(Enum):
    """Never passed through `register_enum`."""

    ONE = 1


@register_enum
class _Half(Enum):
    """Registered, but a float value would not serialise."""

    HALF = 0.5


@register_enum
class _Big(Enum):
    """Registered by value, but its int value is over the bit limit."""

    HUGE = 1 << 2049


def test_check_value_error_message_names_path_and_type() -> None:
    """A human reading the message sees where the value is and what it was."""
    with pytest.raises(ValueTypeError, match=r"a\.0: float is not an allowed value type"):
        check_value(frozendict({"a": (1.5,)}))


def test_check_value_refuses_a_huge_int_key_without_printing_it() -> None:
    """`repr` of a 5000-digit int raises `ValueError`; the refusal must be a `ValueTypeError`."""
    with pytest.raises(ValueTypeError, match="key is a int, not a str"):
        check_value(frozendict({10**5000: 1}))


@pytest.mark.parametrize(
    ("value", "message"),
    [
        (_Loose.ONE, "p.q: enum _Loose is not registered with register_enum"),
        (_Half.HALF, "p.q: enum member _Half.HALF has a float value"),
        (_Big.HUGE, "p.q: int of 2050 bits is over the 2048-bit limit"),
        (Decimal("NaN"), "p.q: Decimal NaN is not finite"),
        (Decimal("1E+1001"), "p.q: Decimal 1E+1001 has an exponent beyond 1000"),
    ],
    ids=["unregistered-enum", "float-enum", "huge-int-enum", "decimal-not-finite", "decimal-exponent"],
)
def test_check_value_refuses_an_enum_member_or_decimal_by_text_and_path(value: Enum | Decimal, message: str) -> None:
    """An enum member or Decimal the kernel cannot store is refused with its reason and where it sits."""
    with pytest.raises(ValueTypeError, match=re.escape(message)) as excinfo:
        check_value(value, path=("p", "q"))
    assert str(excinfo.value) == message
    assert excinfo.value.path == ("p", "q")
