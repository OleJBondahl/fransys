"""The words of a core or wire key: one join, one cross-section spelling (design 7.7).

Value formatters: they read no model and take no `PrintContext`.
"""

lazy from decimal import Decimal

from fransys_model.kernel import decimal_text


def join_words(*words: str | None) -> str:
    """The set words, space-joined."""
    return " ".join(word for word in words if word)


def quantity_text(value: Decimal | None, symbol: str = "", sep: str = " ", unknown: str = "") -> str:
    """A quantity as printed: `decimal_text` of the number, `sep`, the unit `symbol` (none for a bare number); `None` prints `unknown`."""
    if value is None:
        return unknown
    return f"{decimal_text(value)}{sep}{symbol}" if symbol else decimal_text(value)


def marking_text(colour: str, mm2: Decimal | None) -> str:
    """A wire's marking: its colour then its size, `BK 1`; an unknown size prints the colour alone (WM4)."""
    return join_words(colour, quantity_text(mm2))


def core_text(index: int, colour: str, label: str | None, mark: str = "") -> str:
    """A core's text: its index, its colour when it has one, its label when set, then `mark`."""
    return join_words(str(index), colour, label, mark)
