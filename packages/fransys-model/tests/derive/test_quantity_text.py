"""One quantity printer: the number in `decimal_text` spelling, then the unit symbol (R4479)."""

from decimal import Decimal

from fransys_model.derive import quantity_text
from fransys_model.elecdef import Unit


def test_the_printed_quantities_equal_the_one_printer() -> None:
    assert quantity_text(Decimal("24.0"), Unit.V.symbol) == "24 V"
    assert quantity_text(Decimal("24.0"), Unit.V.symbol, "") == "24V"
    assert quantity_text(Decimal("1.50"), "mm²") == "1.5 mm²"
